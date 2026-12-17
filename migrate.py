"""DB 마이그레이션. migrations/의 번호 붙은 SQL 파일을 차례로 한 번씩 적용하고, 앱 표가 비어 있으면 목업 데이터를 넣는다.

실행: python migrate.py            적용하지 않은 파일을 적용한다
      python migrate.py --status   적용한 것과 남은 것만 본다
접속 정보는 .env에서 읽는다(.env.example 참고). 같은 파일을 로컬과 RDS에 같은 순서로 적용한다.

규칙
- 파일 이름은 NNNN_설명.sql이다. 번호 순서대로 적용하고, 적용한 기록은 public.schema_migrations에 남긴다.
- 적용한 파일은 고치지 않는다. 바꿀 것이 있으면 다음 번호의 새 파일을 만든다. 고친 것이 보이면 멈춘다.
- 파일 하나를 트랜잭션 하나로 적용한다. 중간에 실패하면 그 파일은 하나도 적용되지 않는다. 파일 안에 BEGIN, COMMIT을 쓰지 않는다.
- 운영 DB에 적용하기 전에는 RDS 스냅샷(백업)을 먼저 만든다.
"""

import hashlib
import pathlib
import re
import sys

import db

MIGRATIONS = pathlib.Path(__file__).parent / "migrations"
FILE_NAME = re.compile(r"(\d{4})_[a-z0-9_]+\.sql")
LOCK_KEY = 4207   # 두 곳에서 동시에 적용하지 않게 잡는 advisory lock 번호
TABLE = """
CREATE TABLE IF NOT EXISTS public.schema_migrations (
  version text PRIMARY KEY,
  name text NOT NULL,
  checksum text NOT NULL,
  applied_at timestamptz NOT NULL DEFAULT now()
)
"""


class MigrationError(Exception):
    """마이그레이션 파일이 틀렸거나, 적용한 파일이 바뀌었을 때 낸다."""


def files(folder=MIGRATIONS):
    """마이그레이션 파일을 번호 순서로 돌려준다."""
    found = sorted(pathlib.Path(folder).glob("*.sql"))
    for path in found:
        if not FILE_NAME.fullmatch(path.name):
            raise MigrationError(f"파일 이름이 NNNN_설명.sql 꼴이 아닙니다: {path.name}")
    versions = [p.name[:4] for p in found]
    repeated = sorted({v for v in versions if versions.count(v) > 1})
    if repeated:
        raise MigrationError(f"같은 번호의 파일이 둘 이상 있습니다: {repeated}")
    return found


def checksum(path):
    """파일 내용의 sha256. 줄바꿈(CRLF, LF)이 달라도 같은 값이 되게 LF로 맞춘다."""
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def applied(conn):
    """적용한 버전 → 체크섬. 기록 표가 아직 없으면 빈 dict."""
    if conn.execute("SELECT to_regclass('public.schema_migrations') AS t").fetchone()["t"] is None:
        return {}
    return {row["version"]: row["checksum"] for row in conn.execute("SELECT version, checksum FROM public.schema_migrations")}


def pending(conn, folder=MIGRATIONS):
    """적용하지 않은 파일 이름들. 적용한 파일이 바뀌었으면 MigrationError."""
    done = applied(conn)
    waiting = []
    for path in files(folder):
        version = path.name[:4]
        if version not in done:
            waiting.append(path.name)
        elif done[version] != checksum(path):
            raise MigrationError(f"이미 적용한 {path.name}이 바뀌었습니다. 되돌리고, 바꿀 것은 새 번호 파일로 만드세요.")
    return waiting


def migrate(conn, folder=MIGRATIONS):
    """남은 파일을 차례로 적용한다. 적용한 파일 이름들을 돌려준다."""
    paths = files(folder)
    with conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK_KEY,))
        conn.execute(TABLE)
    done = []
    for path in paths:
        version = path.name[:4]
        with conn.transaction():
            conn.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK_KEY,))
            row = conn.execute("SELECT checksum FROM public.schema_migrations WHERE version = %s", (version,)).fetchone()
            if row:
                if row["checksum"] != checksum(path):
                    raise MigrationError(f"이미 적용한 {path.name}이 바뀌었습니다. 되돌리고, 바꿀 것은 새 번호 파일로 만드세요.")
                continue
            conn.execute(path.read_text(encoding="utf-8"))
            conn.execute("INSERT INTO public.schema_migrations (version, name, checksum) VALUES (%s, %s, %s)",
                         (version, path.name, checksum(path)))
        done.append(path.name)
    return done


def main():
    db.load_env()
    with db.connect() as conn:
        if "--status" in sys.argv:
            done = applied(conn)
            print("적용함:", ", ".join(sorted(done)) or "없음")
            print("남음:", ", ".join(pending(conn)) or "없음")
            return
        done = migrate(conn)
        seeded = db.seed_app(conn)
    print("적용함:", ", ".join(done) or "새로 적용한 파일 없음")
    print("목업 데이터:", "넣음" if seeded else "이미 있음")


if __name__ == "__main__":
    main()
