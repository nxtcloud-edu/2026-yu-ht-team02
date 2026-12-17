"""SQLite 스키마와 조회. 제품, 성분, 성분 계열, 겹침 규칙, 피부 타입별 상한을 담는다.

DB 파일이 비어 있으면 seed.py의 목업 데이터를 넣는다.
"""

import sqlite3

import seed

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
    name TEXT NOT NULL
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
CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY,
    brand TEXT NOT NULL,
    name TEXT NOT NULL,
    category TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS product_ingredients (
    product_id INTEGER NOT NULL REFERENCES products(id),
    ingredient_id INTEGER NOT NULL REFERENCES ingredients(id),
    position INTEGER NOT NULL,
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
"""


def open_db(path):
    """준비된 DB를 연다. 표와 데이터는 connect()가 먼저 만들어 둔다."""
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def connect(path):
    """DB를 열고, 표를 만들고, 비어 있으면 목업 데이터를 넣는다."""
    conn = open_db(path)
    conn.executescript(SCHEMA)
    if conn.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 0:
        _seed(conn)
    return conn


def _seed(conn):
    with conn:
        conn.executemany("INSERT INTO families VALUES (?, ?, ?, ?, ?, ?)", seed.FAMILIES)
        conn.executemany("INSERT INTO skin_types VALUES (?, ?)", seed.SKIN_TYPES)
        conn.executemany("INSERT INTO skin_limits VALUES (?, ?, ?, ?)", seed.SKIN_LIMITS)
        conn.executemany("INSERT INTO ingredients (name, inci, family) VALUES (?, ?, ?)", seed.INGREDIENTS)
        ingredient_ids = {row["name"]: row["id"] for row in conn.execute("SELECT id, name FROM ingredients")}
        for brand, name, category, ingredients in seed.PRODUCTS:
            product_id = conn.execute("INSERT INTO products (brand, name, category) VALUES (?, ?, ?)",
                                      (brand, name, category)).lastrowid
            conn.executemany("INSERT INTO product_ingredients VALUES (?, ?, ?)",
                             [(product_id, ingredient_ids[n], i) for i, n in enumerate(ingredients)])
        conn.executemany("INSERT INTO conflict_rules (family_a, family_b, severity, advice, source) "
                         "VALUES (?, ?, ?, ?, ?)", [(*rule, seed.SOURCE) for rule in seed.CONFLICT_RULES])


def products(conn, ids=None):
    """제품 목록과 각 제품의 성분(성분표 순서). ids가 있으면 그 제품만."""
    query = "SELECT id, brand, name, category FROM products"
    params = []
    if ids is not None:
        query += f" WHERE id IN ({','.join('?' * len(ids))})"
        params = list(ids)
    found = {row["id"]: {**dict(row), "ingredients": []} for row in conn.execute(query + " ORDER BY id", params)}
    if not found:
        return []
    rows = conn.execute(
        "SELECT pi.product_id, i.name, i.inci, i.family, f.active "
        "FROM product_ingredients pi JOIN ingredients i ON i.id = pi.ingredient_id "
        "JOIN families f ON f.name = i.family "
        f"WHERE pi.product_id IN ({','.join('?' * len(found))}) ORDER BY pi.product_id, pi.position",
        list(found))
    for row in rows:
        found[row["product_id"]]["ingredients"].append(
            {"name": row["name"], "inci": row["inci"], "family": row["family"], "active": bool(row["active"])})
    return list(found.values())


def families(conn):
    return {row["name"]: dict(row) for row in conn.execute("SELECT * FROM families")}


def skin_types(conn):
    return [dict(row) for row in conn.execute("SELECT code, name FROM skin_types ORDER BY rowid")]


def skin_limits(conn, skin_type):
    """그 피부 타입의 계열별 주당 상한과 메모."""
    rows = conn.execute("SELECT family, max_per_week, note FROM skin_limits WHERE skin_type = ?", (skin_type,))
    return {row["family"]: dict(row) for row in rows}


def conflict_rules(conn):
    return [dict(row) for row in conn.execute("SELECT family_a, family_b, severity, advice, source FROM conflict_rules")]
