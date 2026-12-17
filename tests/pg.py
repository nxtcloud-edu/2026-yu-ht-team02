"""테스트용 PostgreSQL DB.

테스트를 돌리면 .env의 DB 서버에 임시 데이터베이스(skinary_test_무작위)를 하나 만들고 마이그레이션을 적용한다.
테스트가 끝나면 지운다. 앱이 쓰는 데이터베이스(SKINARY_DB_NAME)에는 손대지 않는다.
"""

import atexit
import secrets

import psycopg
from psycopg import sql

import db
import migrate

_info = None


def database():
    """임시 데이터베이스의 접속 문자열. 처음 부를 때 만든다."""
    global _info
    if _info is None:
        db.load_env()
        name = f"skinary_test_{secrets.token_hex(4)}"
        with psycopg.connect(db.conninfo(), autocommit=True) as admin:
            admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        atexit.register(_drop, name)
        _info = db.conninfo(name)
        with db.connect(_info) as conn:
            migrate.migrate(conn)
    return _info


def _drop(name):
    with psycopg.connect(db.conninfo(), autocommit=True) as admin:
        admin.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name)))


def fresh():
    """앱 표를 비우고 목업 데이터만 다시 넣은 연결. 번호도 1부터 다시 매긴다."""
    conn = db.connect(database())
    conn.execute(sql.SQL("TRUNCATE {} RESTART IDENTITY CASCADE").format(
        sql.SQL(", ").join(sql.Identifier(t) for t in db.APP_TABLES)))
    db.seed_app(conn)
    return conn
