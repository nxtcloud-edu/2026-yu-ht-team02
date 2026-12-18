"""PostgreSQL 접속과 조회. 앱 데이터는 app 스키마에 있다(migrations/0001_app.sql).

표: 제품, 성분과 효과, 성분 계열, 겹침 규칙, 피부 타입, 피부 고민, 사용자가 직접 등록한 제품(custom).
접속 정보는 .env의 SKINARY_DB_* 값에서 읽는다(.env.example 참고). 표를 만들고 바꾸는 일은 migrate.py가 한다.
"""

import os
import pathlib
import re

import psycopg
from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

import infer
import seed

ROOT = pathlib.Path(__file__).parent
CATEGORIES = ("cleanser", "toner", "serum", "treatment", "moisturizer", "sunscreen")
UNKNOWN_FAMILY = "미확인"
TEXT_CHARS = 80
MAX_INGREDIENTS = 120
PRODUCT_LOCK = 4208   # 제품 등록을 한 줄로 세우는 advisory lock 번호(migrate.py는 4207)
# 목업 데이터를 다시 넣을 때 비우는 표. 참조하는 표가 먼저 온다.
APP_TABLES = ("product_ingredients", "concern_ingredients", "ingredient_effects", "conflict_rules", "skin_limits",
              "products", "concerns", "ingredients", "skin_types", "families")


class DataError(Exception):
    """등록하려는 값이 틀렸을 때 낸다."""


class DuplicateProduct(DataError):
    """같은 브랜드와 제품명의 제품이 이미 있을 때 낸다. product_id는 이미 있는 제품의 번호다."""

    def __init__(self, product_id, label):
        super().__init__(f"이미 있는 제품입니다: {label}")
        self.product_id = product_id


def load_env(path=ROOT / ".env"):
    """.env의 KEY=VALUE 줄을 환경변수로 읽는다. 이미 있는 값은 덮어쓰지 않는다."""
    try:
        lines = pathlib.Path(path).read_text(encoding="utf-8").splitlines()
    except OSError:
        return
    for line in lines:
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip())


def conninfo(dbname=None):
    """접속 문자열. dbname을 주면 그 데이터베이스에 붙는다(테스트용 임시 DB)."""
    missing = [k for k in ("SKINARY_DB_HOST", "SKINARY_DB_USERNAME", "SKINARY_DB_PW") if not os.environ.get(k)]
    if missing:
        raise RuntimeError(f"DB 접속 정보가 없습니다: {', '.join(missing)}. .env.example을 보고 .env에 적습니다.")
    return make_conninfo(
        host=os.environ["SKINARY_DB_HOST"], port=os.environ.get("SKINARY_DB_PORT") or "5432",
        dbname=dbname or os.environ.get("SKINARY_DB_NAME") or "postgres",
        user=os.environ["SKINARY_DB_USERNAME"], password=os.environ["SKINARY_DB_PW"],
        sslmode=os.environ.get("SKINARY_DB_SSLMODE") or "require", connect_timeout=10,
        options="-c search_path=app,public", application_name="skinary")


def connect(info=None):
    """연결 하나. 문장마다 바로 반영하고(autocommit), 여러 문장을 묶을 때는 conn.transaction()을 쓴다."""
    return psycopg.connect(info or conninfo(), autocommit=True, row_factory=dict_row)


def make_pool(info=None, max_size=5):
    """서버가 요청마다 빌려 쓰는 연결 묶음. 처음 연결이 10초 안에 안 되면 멈춘다."""
    pool = ConnectionPool(info or conninfo(), min_size=1, max_size=max_size, open=True,
                          kwargs={"autocommit": True, "row_factory": dict_row})
    pool.wait(timeout=10)
    return pool


# ---- 목업 데이터 ----

def seed_app(conn):
    """app 표가 비어 있으면 seed.py의 목업 데이터를 넣는다. 넣었으면 True."""
    with conn.transaction():
        if conn.execute("SELECT EXISTS (SELECT 1 FROM products) AS found").fetchone()["found"]:
            return False
        with conn.cursor() as cur:
            cur.executemany("INSERT INTO families VALUES (%s, %s, %s, %s, %s, %s)",
                            [(name, bool(active), *rest) for name, active, *rest in seed.FAMILIES])
            cur.executemany("INSERT INTO skin_types VALUES (%s, %s, %s, %s, %s)",
                            [(*row, order) for order, row in enumerate(seed.SKIN_TYPES)])
            cur.executemany("INSERT INTO skin_limits VALUES (%s, %s, %s, %s)", seed.SKIN_LIMITS)
            cur.executemany("INSERT INTO ingredients (name, inci, family) VALUES (%s, %s, %s)",
                            [(name, inci, family) for name, inci, family, _ in seed.INGREDIENTS])
            ids = {row["name"]: row["id"] for row in cur.execute("SELECT id, name FROM ingredients")}
            cur.executemany("INSERT INTO ingredient_effects VALUES (%s, %s, %s)",
                            [(ids[name], effect, position) for name, _, _, effects in seed.INGREDIENTS
                             for position, effect in enumerate(effects)])
            cur.executemany("INSERT INTO products (brand, name, category, price, volume_ml, rating, review_count) "
                            "VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id",
                            [row[:7] for row in seed.PRODUCTS], returning=True)
            product_ids = [result.fetchone()["id"] for result in cur.results()]
            rows = []
            for product_id, product in zip(product_ids, seed.PRODUCTS):
                for position, item in enumerate(product[7]):
                    ingredient, percent = item if isinstance(item, tuple) else (item, None)
                    rows.append((product_id, ids[ingredient], position, percent))
            cur.executemany("INSERT INTO product_ingredients VALUES (%s, %s, %s, %s)", rows)
            cur.executemany("INSERT INTO conflict_rules (family_a, family_b, severity, advice, source) "
                            "VALUES (%s, %s, %s, %s, %s)", [(*rule, seed.SOURCE) for rule in seed.CONFLICT_RULES])
            cur.executemany("INSERT INTO concerns VALUES (%s, %s, %s)",
                            [(code, name, order) for order, (code, name, _) in enumerate(seed.CONCERNS)])
            cur.executemany("INSERT INTO concern_ingredients VALUES (%s, %s, %s, %s)",
                            [(code, ids[ingredient], why, position) for code, _, items in seed.CONCERNS
                             for position, (ingredient, why) in enumerate(items)])
    return True


# ---- 조회 ----

def _effects(conn):
    """성분 번호 → 효과 목록."""
    effects = {}
    for row in conn.execute("SELECT ingredient_id, effect FROM ingredient_effects ORDER BY ingredient_id, position"):
        effects.setdefault(row["ingredient_id"], []).append(row["effect"])
    return effects


def photo_url(photo):
    """photo 값 → 화면에서 쓰는 주소. 올린 파일 이름은 /uploads/ 아래이고, http(s)로 시작하는 외부 주소는 그대로 쓴다."""
    if not photo:
        return None
    if photo.startswith(("http://", "https://")):
        return photo
    return f"/uploads/{photo}"
def products(conn, ids=None):
    """제품 목록과 각 제품의 성분(성분표 순서, 함량, 효과). ids가 있으면 그 제품만."""
    if ids is not None and not ids:
        return []
    query, params = "SELECT * FROM products", []
    if ids is not None:
        query, params = query + " WHERE id = ANY(%s)", [list(ids)]
    found = {}
    for row in conn.execute(query + " ORDER BY id", params):
        found[row["id"]] = {
            "id": row["id"], "brand": row["brand"], "name": row["name"], "manufacturer": row["manufacturer"],
            "category": row["category"],
            "price": row["price"], "volumeMl": row["volume_ml"], "rating": row["rating"],
            "reviewCount": row["review_count"], "custom": row["custom"],
            "photo": photo_url(row["photo"]), "ingredients": []}
    if not found:
        return []
    effects = _effects(conn)
    rows = conn.execute(
        "SELECT pi.product_id, pi.percent, i.id, i.name, i.inci, i.family, f.active "
        "FROM product_ingredients pi JOIN ingredients i ON i.id = pi.ingredient_id "
        "JOIN families f ON f.name = i.family "
        "WHERE pi.product_id = ANY(%s) ORDER BY pi.product_id, pi.position", [list(found)])
    for row in rows:
        found[row["product_id"]]["ingredients"].append({
            "name": row["name"], "inci": row["inci"], "family": row["family"], "active": row["active"],
            "percent": row["percent"], "effects": effects.get(row["id"], []), "base": row["name"], "inferred": False})
    # 성분표가 없는 제품은 제품명에서 성분을 추정한다(infer.py). 추정한 성분은 inferred가 참이다.
    bare = [p for p in found.values() if not p["ingredients"]]
    if bare:
        dictionary = {row["name"]: {"family": row["family"], "active": row["active"], "effects": effects.get(row["id"], [])}
                      for row in conn.execute("SELECT i.id, i.name, i.family, f.active FROM ingredients i "
                                              "JOIN families f ON f.name = i.family")}
        for product in bare:
            product["ingredients"] = infer.infer(product["name"], dictionary)
    return list(found.values())


def families(conn):
    return {row["name"]: row for row in conn.execute("SELECT * FROM families")}


def skin_types(conn):
    return [{"code": row["code"], "name": row["name"], "description": row["description"],
             "recoveryNights": row["recovery_nights"]}
            for row in conn.execute("SELECT * FROM skin_types ORDER BY sort_order")]


def skin_limits(conn, skin_type):
    """그 피부 타입의 계열별 주당 상한과 메모."""
    rows = conn.execute("SELECT family, max_per_week, note FROM skin_limits WHERE skin_type = %s", [skin_type])
    return {row["family"]: row for row in rows}


def conflict_rules(conn):
    return conn.execute("SELECT family_a, family_b, severity, advice, source FROM conflict_rules ORDER BY id").fetchall()


def concerns(conn):
    """피부 고민과 고민마다 필요한 성분(까닭, 효과)."""
    effects = _effects(conn)
    found = {row["code"]: {"code": row["code"], "name": row["name"], "ingredients": []}
             for row in conn.execute("SELECT code, name FROM concerns ORDER BY sort_order")}
    rows = conn.execute("SELECT ci.concern, ci.why, i.id, i.name FROM concern_ingredients ci "
                        "JOIN ingredients i ON i.id = ci.ingredient_id ORDER BY ci.concern, ci.position")
    for row in rows:
        found[row["concern"]]["ingredients"].append(
            {"name": row["name"], "why": row["why"], "effects": effects.get(row["id"], [])})
    return list(found.values())


def ingredients(conn):
    """DB의 성분 목록. 성분마다 효과와, 그 성분이 필요한 피부 고민(까닭 포함)을 붙인다."""
    effects = _effects(conn)
    found = {row["id"]: {"name": row["name"], "inci": row["inci"], "family": row["family"], "active": row["active"],
                         "effects": effects.get(row["id"], []), "concerns": []}
             for row in conn.execute("SELECT i.id, i.name, i.inci, i.family, f.active FROM ingredients i "
                                     "JOIN families f ON f.name = i.family ORDER BY i.id")}
    rows = conn.execute("SELECT ci.ingredient_id, ci.why, c.code, c.name FROM concern_ingredients ci "
                        "JOIN concerns c ON c.code = ci.concern ORDER BY c.sort_order, ci.position")
    for row in rows:
        found[row["ingredient_id"]]["concerns"].append({"code": row["code"], "name": row["name"], "why": row["why"]})
    return list(found.values())
# ---- 제품 직접 등록 ----

# 쉼표, 줄바꿈, 세미콜론으로 나눈다. "1,2-헥산다이올"처럼 숫자 사이의 쉼표는 나누지 않는다.
SPLIT = re.compile(r"(?<!\d),|,(?!\d)|\n|;")
PERCENT = re.compile(r"[(\[]?\s*(\d+(?:\.\d+)?)\s*%\s*[)\]]?")


def normalize(name):
    """성분 이름을 비교할 꼴로 바꾼다. 띄어쓰기, 하이픈, 괄호, 대소문자를 무시한다."""
    return re.sub(r"[\s\-_()]", "", name).lower()


def parse_ingredient_list(text):
    """전성분 글을 (이름, 함량 % 또는 None) 목록으로 나눈다. 같은 이름은 처음 것만 둔다."""
    items, seen = [], set()
    for part in SPLIT.split(str(text or "")):
        found = PERCENT.search(part)
        percent = float(found.group(1)) if found else None
        name = PERCENT.sub(" ", part).strip(" \t\r.")
        key = normalize(name)
        if key and key not in seen:
            seen.add(key)
            items.append((name, percent))
    return items


def _text(value, label):
    text = str(value or "").strip()
    if not text:
        raise DataError(f"{label}이(가) 비어 있습니다.")
    if len(text) > TEXT_CHARS:
        raise DataError(f"{label}은(는) {TEXT_CHARS}자까지입니다.")
    return text


def add_product(conn, brand, name, category, ingredients_text, photo=None, manufacturer=None):
    """사용자가 적은 제품을 등록한다. 돌려주는 값: (제품 번호, DB가 효과를 모르는 성분 이름들).

    성분은 한글 이름이나 INCI로 DB의 성분과 맞춘다. 맞는 것이 없으면 미확인 계열로 새로 넣는다.
    제조사는 적지 않아도 된다. 비우면 모르는 것으로 둔다.
    """
    brand, name = _text(brand, "브랜드"), _text(name, "제품명")
    manufacturer = _text(manufacturer, "제조사") if str(manufacturer or "").strip() else None
    if category not in CATEGORIES:
        raise DataError(f"종류는 {', '.join(CATEGORIES)} 가운데 하나입니다.")
    items = parse_ingredient_list(ingredients_text)
    if not items:
        raise DataError("전성분을 한 개 이상 적습니다.")
    if len(items) > MAX_INGREDIENTS:
        raise DataError(f"전성분은 {MAX_INGREDIENTS}개까지입니다.")
    for label, percent in items:
        if percent is not None and not 0 < percent <= 100:
            raise DataError(f"{label}의 함량 {percent}%가 0~100% 밖입니다.")

    with conn.transaction():
        # 같은 제품을 동시에 두 번 등록하지 못하게 등록을 한 줄로 세운다. 이름은 띄어쓰기·대소문자를 무시하고 비교한다.
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (PRODUCT_LOCK,))
        same = (normalize(brand), normalize(name))
        for row in conn.execute("SELECT id, brand, name FROM products ORDER BY id"):
            if (normalize(row["brand"]), normalize(row["name"])) == same:
                raise DuplicateProduct(row["id"], f"{row['brand']} {row['name']}")
        known = {}
        for row in conn.execute("SELECT id, name, inci, family FROM ingredients"):
            for label in (row["name"], row["inci"]):
                if label:
                    known.setdefault(normalize(label), (row["id"], row["family"]))
        product_id = conn.execute("INSERT INTO products (brand, name, manufacturer, category, custom, photo) "
                                  "VALUES (%s, %s, %s, %s, true, %s) RETURNING id",
                                  [brand, name, manufacturer, category, photo]).fetchone()["id"]
        unknown, used, rows = [], set(), []
        for label, percent in items:
            ingredient_id, family = known.get(normalize(label), (None, None))
            if ingredient_id is None:
                ingredient_id = conn.execute("INSERT INTO ingredients (name, family) VALUES (%s, %s) RETURNING id",
                                             [label, UNKNOWN_FAMILY]).fetchone()["id"]
                family = UNKNOWN_FAMILY
                known[normalize(label)] = (ingredient_id, family)
            # "글리세린"과 "Glycerin"처럼 같은 성분을 두 번 적으면 처음 것만 둔다.
            if ingredient_id in used:
                continue
            used.add(ingredient_id)
            if family == UNKNOWN_FAMILY:
                unknown.append(label)
            rows.append((product_id, ingredient_id, len(rows), percent))
        with conn.cursor() as cur:
            cur.executemany("INSERT INTO product_ingredients VALUES (%s, %s, %s, %s)", rows)
    return product_id, unknown
