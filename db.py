"""SQLite 스키마와 조회. 제품, 성분과 효과, 성분 계열, 겹침 규칙, 피부 타입, 피부 고민을 담는다.

DB 파일이 비어 있으면 seed.py의 목업 데이터를 넣는다.
사용자가 직접 등록한 제품(custom)도 같은 표에 들어간다.
"""

import re
import sqlite3

import seed

SCHEMA_VERSION = 2
CATEGORIES = ("cleanser", "toner", "serum", "treatment", "moisturizer", "sunscreen")
UNKNOWN_FAMILY = "미확인"
TEXT_CHARS = 80
MAX_INGREDIENTS = 120

SCHEMA = """
CREATE TABLE IF NOT EXISTS families (
    name TEXT PRIMARY KEY,
    active INTEGER NOT NULL,
    irritation INTEGER NOT NULL,
    time TEXT NOT NULL CHECK (time IN ('AM', 'PM', 'BOTH')),
    start_per_week INTEGER NOT NULL,
    max_per_week INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS skin_types (
    code TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    recovery_nights INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS skin_limits (
    skin_type TEXT NOT NULL REFERENCES skin_types(code),
    family TEXT NOT NULL REFERENCES families(name),
    max_per_week INTEGER NOT NULL,
    note TEXT NOT NULL,
    PRIMARY KEY (skin_type, family)
);
CREATE TABLE IF NOT EXISTS ingredients (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    inci TEXT NOT NULL,
    family TEXT NOT NULL REFERENCES families(name)
);
CREATE TABLE IF NOT EXISTS ingredient_effects (
    ingredient_id INTEGER NOT NULL REFERENCES ingredients(id),
    effect TEXT NOT NULL,
    PRIMARY KEY (ingredient_id, effect)
);
CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY,
    brand TEXT NOT NULL,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    price INTEGER,
    volume_ml REAL,
    rating REAL,
    review_count INTEGER NOT NULL DEFAULT 0,
    custom INTEGER NOT NULL DEFAULT 0,
    photo TEXT
);
CREATE TABLE IF NOT EXISTS product_ingredients (
    product_id INTEGER NOT NULL REFERENCES products(id),
    ingredient_id INTEGER NOT NULL REFERENCES ingredients(id),
    position INTEGER NOT NULL,
    percent REAL,
    PRIMARY KEY (product_id, ingredient_id)
);
CREATE TABLE IF NOT EXISTS conflict_rules (
    id INTEGER PRIMARY KEY,
    family_a TEXT NOT NULL REFERENCES families(name),
    family_b TEXT NOT NULL REFERENCES families(name),
    severity TEXT NOT NULL CHECK (severity IN ('avoid', 'caution')),
    advice TEXT NOT NULL,
    source TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS concerns (
    code TEXT PRIMARY KEY,
    name TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS concern_ingredients (
    concern TEXT NOT NULL REFERENCES concerns(code),
    ingredient_id INTEGER NOT NULL REFERENCES ingredients(id),
    why TEXT NOT NULL,
    PRIMARY KEY (concern, ingredient_id)
);
"""


class DataError(Exception):
    """등록하려는 값이 틀렸을 때 낸다."""


def open_db(path):
    """준비된 DB를 연다. 표와 데이터는 connect()가 먼저 만들어 둔다."""
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def connect(path):
    """DB를 열고, 표를 만들고, 비어 있으면 목업 데이터를 넣는다.

    형식이 다른 옛 DB 파일은 고치지 않고 멈춘다. 그 안에 직접 등록한 제품이 있을 수 있기 때문이다.
    """
    conn = open_db(path)
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    has_tables = conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'products'").fetchone()
    if has_tables and version != SCHEMA_VERSION:
        conn.close()
        raise RuntimeError(f"DB 형식이 다릅니다(파일 v{version}, 코드 v{SCHEMA_VERSION}). 서버를 끄고 {path} 파일을 "
                           "옮기거나 지운 뒤 다시 켜면 목업 데이터로 새로 만듭니다.")
    conn.executescript(SCHEMA)
    conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
    if conn.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 0:
        _seed(conn)
    return conn


def _seed(conn):
    with conn:
        conn.executemany("INSERT INTO families VALUES (?, ?, ?, ?, ?, ?)", seed.FAMILIES)
        conn.executemany("INSERT INTO skin_types VALUES (?, ?, ?, ?)", seed.SKIN_TYPES)
        conn.executemany("INSERT INTO skin_limits VALUES (?, ?, ?, ?)", seed.SKIN_LIMITS)
        for name, inci, family, effects in seed.INGREDIENTS:
            ingredient_id = conn.execute("INSERT INTO ingredients (name, inci, family) VALUES (?, ?, ?)",
                                         (name, inci, family)).lastrowid
            conn.executemany("INSERT INTO ingredient_effects VALUES (?, ?)", [(ingredient_id, e) for e in effects])
        ids = {row["name"]: row["id"] for row in conn.execute("SELECT id, name FROM ingredients")}
        for brand, name, category, price, volume, rating, reviews, items in seed.PRODUCTS:
            product_id = conn.execute(
                "INSERT INTO products (brand, name, category, price, volume_ml, rating, review_count) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)", (brand, name, category, price, volume, rating, reviews)).lastrowid
            rows = []
            for position, item in enumerate(items):
                ingredient, percent = item if isinstance(item, tuple) else (item, None)
                rows.append((product_id, ids[ingredient], position, percent))
            conn.executemany("INSERT INTO product_ingredients VALUES (?, ?, ?, ?)", rows)
        conn.executemany("INSERT INTO conflict_rules (family_a, family_b, severity, advice, source) "
                         "VALUES (?, ?, ?, ?, ?)", [(*rule, seed.SOURCE) for rule in seed.CONFLICT_RULES])
        for code, name, items in seed.CONCERNS:
            conn.execute("INSERT INTO concerns VALUES (?, ?)", (code, name))
            conn.executemany("INSERT INTO concern_ingredients VALUES (?, ?, ?)",
                             [(code, ids[ingredient], why) for ingredient, why in items])


def _effects(conn):
    """성분 번호 → 효과 목록."""
    effects = {}
    for row in conn.execute("SELECT ingredient_id, effect FROM ingredient_effects ORDER BY rowid"):
        effects.setdefault(row["ingredient_id"], []).append(row["effect"])
    return effects


def products(conn, ids=None):
    """제품 목록과 각 제품의 성분(성분표 순서, 함량, 효과). ids가 있으면 그 제품만."""
    query, params = "SELECT * FROM products", []
    if ids is not None:
        if not ids:
            return []
        query += f" WHERE id IN ({','.join('?' * len(ids))})"
        params = list(ids)
    found = {}
    for row in conn.execute(query + " ORDER BY id", params):
        found[row["id"]] = {
            "id": row["id"], "brand": row["brand"], "name": row["name"], "category": row["category"],
            "price": row["price"], "volumeMl": row["volume_ml"], "rating": row["rating"],
            "reviewCount": row["review_count"], "custom": bool(row["custom"]),
            "photo": f"/uploads/{row['photo']}" if row["photo"] else None, "ingredients": []}
    if not found:
        return []
    effects = _effects(conn)
    rows = conn.execute(
        "SELECT pi.product_id, pi.percent, i.id, i.name, i.inci, i.family, f.active "
        "FROM product_ingredients pi JOIN ingredients i ON i.id = pi.ingredient_id "
        "JOIN families f ON f.name = i.family "
        f"WHERE pi.product_id IN ({','.join('?' * len(found))}) ORDER BY pi.product_id, pi.position",
        list(found))
    for row in rows:
        found[row["product_id"]]["ingredients"].append({
            "name": row["name"], "inci": row["inci"], "family": row["family"], "active": bool(row["active"]),
            "percent": row["percent"], "effects": effects.get(row["id"], [])})
    return list(found.values())


def families(conn):
    return {row["name"]: dict(row) for row in conn.execute("SELECT * FROM families")}


def skin_types(conn):
    return [{"code": row["code"], "name": row["name"], "description": row["description"],
             "recoveryNights": row["recovery_nights"]}
            for row in conn.execute("SELECT * FROM skin_types ORDER BY rowid")]


def skin_limits(conn, skin_type):
    """그 피부 타입의 계열별 주당 상한과 메모."""
    rows = conn.execute("SELECT family, max_per_week, note FROM skin_limits WHERE skin_type = ?", (skin_type,))
    return {row["family"]: dict(row) for row in rows}


def conflict_rules(conn):
    return [dict(row) for row in conn.execute("SELECT family_a, family_b, severity, advice, source FROM conflict_rules")]


def concerns(conn):
    """피부 고민과 고민마다 필요한 성분(까닭, 효과)."""
    effects = _effects(conn)
    found = {row["code"]: {"code": row["code"], "name": row["name"], "ingredients": []}
             for row in conn.execute("SELECT code, name FROM concerns ORDER BY rowid")}
    rows = conn.execute("SELECT ci.concern, ci.why, i.id, i.name FROM concern_ingredients ci "
                        "JOIN ingredients i ON i.id = ci.ingredient_id ORDER BY ci.rowid")
    for row in rows:
        found[row["concern"]]["ingredients"].append(
            {"name": row["name"], "why": row["why"], "effects": effects.get(row["id"], [])})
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


def add_product(conn, brand, name, category, ingredients_text, photo=None):
    """사용자가 적은 제품을 등록한다. 돌려주는 값: (제품 번호, DB가 효과를 모르는 성분 이름들).

    성분은 한글 이름이나 INCI로 DB의 성분과 맞춘다. 맞는 것이 없으면 미확인 계열로 새로 넣는다.
    """
    brand, name = _text(brand, "브랜드"), _text(name, "제품명")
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

    known = {}
    for row in conn.execute("SELECT id, name, inci, family FROM ingredients"):
        for label in (row["name"], row["inci"]):
            if label:
                known.setdefault(normalize(label), (row["id"], row["family"]))
    unknown, used, rows = [], set(), []
    with conn:
        product_id = conn.execute("INSERT INTO products (brand, name, category, custom, photo) VALUES (?, ?, ?, 1, ?)",
                                  (brand, name, category, photo)).lastrowid
        for label, percent in items:
            ingredient_id, family = known.get(normalize(label), (None, None))
            if ingredient_id is None:
                ingredient_id = conn.execute("INSERT INTO ingredients (name, inci, family) VALUES (?, '', ?)",
                                             (label, UNKNOWN_FAMILY)).lastrowid
                family = UNKNOWN_FAMILY
                known[normalize(label)] = (ingredient_id, family)
            # "글리세린"과 "Glycerin"처럼 같은 성분을 두 번 적으면 처음 것만 둔다.
            if ingredient_id in used:
                continue
            used.add(ingredient_id)
            if family == UNKNOWN_FAMILY:
                unknown.append(label)
            rows.append((product_id, ingredient_id, len(rows), percent))
        conn.executemany("INSERT INTO product_ingredients VALUES (?, ?, ?, ?)", rows)
    return product_id, unknown
