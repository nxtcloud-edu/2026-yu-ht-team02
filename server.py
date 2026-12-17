"""Skinary 로컬 서버. JSON API와 화면 파일(static/), 올린 사진(uploads/)을 낸다.

실행: python server.py   → http://127.0.0.1:8800
설정은 .env에서 읽는다(.env.example 참고). 내 컴퓨터(127.0.0.1)에서만 연다.

API
  GET  /api/skin-types        피부 타입 목록
  GET  /api/concerns          피부 고민과 필요한 성분, 추천 정렬 방법
  GET  /api/products          제품과 성분(함량, 효과)
  POST /api/products          제품 직접 등록 {"brand", "name", "category", "ingredients", "photo"}
  POST /api/photos            제품 사진 올리기. 본문이 그림 파일이다
  POST /api/plan              {"productIds", "skinType"} → 겹침, 회복 밤, 한 주 아침·저녁 루틴
  GET  /api/recommendations   ?concerns=acne,pores&sort=score → 고민별 추천 제품
"""

import json
import os
import pathlib
import re
import secrets
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import db
import planner
import recommend

ROOT = pathlib.Path(__file__).parent
STATIC = ROOT / "static"
UPLOADS = ROOT / "uploads"
STATIC_TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
                ".css": "text/css; charset=utf-8"}
PHOTO_TYPES = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp"}
PHOTO_NAME = re.compile(r"[0-9a-f]{16}\.(png|jpg|webp)")
MAX_PHOTO_BYTES = 5_000_000
PHOTO_MESSAGE = ("사진을 저장했습니다. 사진에서 성분을 읽는 기능은 아직 없습니다(AI 연동 단계에서 붙입니다). "
                 "아래에 브랜드, 제품명, 전성분을 적어 등록해 주세요.")
HOST = "127.0.0.1"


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


def looks_like(kind, data):
    """파일 앞부분이 그 그림 형식인지 본다. Content-Type만 믿지 않는다."""
    if kind == "image/png":
        return data.startswith(b"\x89PNG\r\n\x1a\n")
    if kind == "image/jpeg":
        return data.startswith(b"\xff\xd8\xff")
    return data[:4] == b"RIFF" and data[8:12] == b"WEBP"


class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def make_handler(db_path, uploads):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send_body(self, status, data, content_type):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def send_json(self, status, body):
            self.send_body(status, json.dumps(body, ensure_ascii=False).encode("utf-8"),
                           "application/json; charset=utf-8")

        def body_length(self):
            try:
                return int(self.headers.get("Content-Length") or 0)
            except ValueError:
                raise ApiError(400, "Content-Length가 숫자가 아닙니다.")

        def read_json(self):
            try:
                body = json.loads(self.rfile.read(self.body_length()) or b"{}")
            except json.JSONDecodeError:
                raise ApiError(400, "JSON이 아닙니다.")
            if not isinstance(body, dict):
                raise ApiError(400, "JSON 객체를 보냅니다.")
            return body

        def serve_static(self, path):
            name = "index.html" if path == "/" else path.removeprefix("/static/")
            file = (STATIC / name).resolve()
            # static 폴더 밖의 파일은 내지 않는다.
            if STATIC.resolve() not in file.parents or not file.is_file() or file.suffix not in STATIC_TYPES:
                raise ApiError(404, "없는 주소입니다.")
            self.send_body(200, file.read_bytes(), STATIC_TYPES[file.suffix])

        def serve_photo(self, name):
            if not PHOTO_NAME.fullmatch(name) or not (uploads / name).is_file():
                raise ApiError(404, "없는 사진입니다.")
            kind = next(k for k, suffix in PHOTO_TYPES.items() if name.endswith(suffix))
            self.send_body(200, (uploads / name).read_bytes(), kind)

        def save_photo(self):
            kind = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            if kind not in PHOTO_TYPES:
                raise ApiError(400, "PNG, JPEG, WEBP 사진만 올립니다.")
            length = self.body_length()
            if length <= 0:
                raise ApiError(400, "사진이 비어 있습니다.")
            if length > MAX_PHOTO_BYTES:
                self.close_connection = True   # 읽지 않은 본문이 다음 요청으로 섞이지 않게 연결을 닫는다
                raise ApiError(413, f"사진은 {MAX_PHOTO_BYTES // 1_000_000}MB까지입니다.")
            data = self.rfile.read(length)
            if not looks_like(kind, data):
                raise ApiError(400, "사진 파일이 아닙니다.")
            name = secrets.token_hex(8) + PHOTO_TYPES[kind]
            (uploads / name).write_bytes(data)
            self.send_json(201, {"photo": name, "url": f"/uploads/{name}", "message": PHOTO_MESSAGE})

        def register_product(self):
            body = self.read_json()
            photo = body.get("photo")
            if photo is not None and not (isinstance(photo, str) and PHOTO_NAME.fullmatch(photo)
                                          and (uploads / photo).is_file()):
                raise ApiError(400, "올린 사진을 찾지 못했습니다.")
            with closing(db.open_db(db_path)) as conn:
                product_id, unknown = db.add_product(conn, body.get("brand"), body.get("name"), body.get("category"),
                                                     body.get("ingredients"), photo)
                product = db.products(conn, [product_id])[0]
            self.send_json(201, {"product": product, "unknown": unknown})

        def do_GET(self):
            parsed = urlparse(self.path)
            path = parsed.path
            try:
                if path == "/api/skin-types":
                    with closing(db.open_db(db_path)) as conn:
                        return self.send_json(200, {"skinTypes": db.skin_types(conn)})
                if path == "/api/concerns":
                    sorts = [{"code": code, "name": name} for code, name in recommend.SORTS.items()]
                    with closing(db.open_db(db_path)) as conn:
                        return self.send_json(200, {"concerns": db.concerns(conn), "sorts": sorts})
                if path == "/api/products":
                    with closing(db.open_db(db_path)) as conn:
                        return self.send_json(200, {"products": db.products(conn)})
                if path == "/api/recommendations":
                    query = parse_qs(parsed.query)
                    codes = [c for c in ",".join(query.get("concerns", [])).split(",") if c]
                    sort = query.get("sort", ["score"])[0]
                    with closing(db.open_db(db_path)) as conn:
                        return self.send_json(200, recommend.recommend(conn, codes, sort))
                if path.startswith("/uploads/"):
                    return self.serve_photo(path.removeprefix("/uploads/"))
                if path == "/" or path.startswith("/static/"):
                    return self.serve_static(path)
                raise ApiError(404, "없는 주소입니다.")
            except recommend.RecommendError as error:
                self.send_json(400, {"error": str(error)})
            except ApiError as error:
                self.send_json(error.status, {"error": str(error)})

        def do_POST(self):
            path = urlparse(self.path).path
            try:
                if path == "/api/plan":
                    body = self.read_json()
                    ids = body.get("productIds")
                    if not isinstance(ids, list) or not all(isinstance(i, int) for i in ids):
                        raise ApiError(400, "productIds는 숫자 목록입니다.")
                    with closing(db.open_db(db_path)) as conn:
                        return self.send_json(200, planner.make_plan(conn, ids, str(body.get("skinType") or "")))
                if path == "/api/products":
                    return self.register_product()
                if path == "/api/photos":
                    return self.save_photo()
                raise ApiError(404, "없는 주소입니다.")
            except (planner.PlanError, db.DataError) as error:
                self.send_json(400, {"error": str(error)})
            except ApiError as error:
                self.send_json(error.status, {"error": str(error)})

    return Handler


def serve(db_path, port, uploads=UPLOADS):
    """DB와 사진 폴더를 한 번 준비하고 서버를 만든다. 요청마다 DB를 열고 닫는다."""
    db.connect(db_path).close()
    uploads = pathlib.Path(uploads)
    uploads.mkdir(parents=True, exist_ok=True)
    return ThreadingHTTPServer((HOST, port), make_handler(db_path, uploads))


def main():
    load_env()
    port = int(os.environ.get("SKINARY_PORT", "8800"))
    db_path = ROOT / os.environ.get("SKINARY_DB", "skinary.db")
    server = serve(db_path, port)
    print(f"Skinary: http://{HOST}:{port}  (끝내려면 Ctrl+C)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
