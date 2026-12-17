"""Skinary 로컬 서버. JSON API와 화면 파일(static/)을 낸다.

실행: python server.py   → http://127.0.0.1:8800
설정은 .env에서 읽는다(.env.example 참고). 내 컴퓨터(127.0.0.1)에서만 연다.

API
  GET  /api/skin-types   피부 타입 목록
  GET  /api/products     제품과 성분 목록
  POST /api/plan         {"productIds": [...], "skinType": "oily"} → 겹침과 주간 계획
"""

import json
import os
import pathlib
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

import db
import planner

ROOT = pathlib.Path(__file__).parent
STATIC = ROOT / "static"
STATIC_TYPES = {".html": "text/html", ".js": "text/javascript", ".css": "text/css"}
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


class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def make_handler(db_path):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send_body(self, status, data, content_type):
            self.send_response(status)
            self.send_header("Content-Type", content_type + "; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def send_json(self, status, body):
            self.send_body(status, json.dumps(body, ensure_ascii=False).encode("utf-8"), "application/json")

        def read_json(self):
            length = int(self.headers.get("Content-Length") or 0)
            try:
                body = json.loads(self.rfile.read(length) or b"{}")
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

        def do_GET(self):
            path = urlparse(self.path).path
            try:
                if path == "/api/skin-types":
                    with closing(db.open_db(db_path)) as conn:
                        return self.send_json(200, {"skinTypes": db.skin_types(conn)})
                if path == "/api/products":
                    with closing(db.open_db(db_path)) as conn:
                        return self.send_json(200, {"products": db.products(conn)})
                if path == "/" or path.startswith("/static/"):
                    return self.serve_static(path)
                raise ApiError(404, "없는 주소입니다.")
            except ApiError as error:
                self.send_json(error.status, {"error": str(error)})

        def do_POST(self):
            path = urlparse(self.path).path
            try:
                if path != "/api/plan":
                    raise ApiError(404, "없는 주소입니다.")
                body = self.read_json()
                ids = body.get("productIds")
                if not isinstance(ids, list) or not all(isinstance(i, int) for i in ids):
                    raise ApiError(400, "productIds는 숫자 목록입니다.")
                with closing(db.open_db(db_path)) as conn:
                    plan = planner.make_plan(conn, ids, str(body.get("skinType") or ""))
                self.send_json(200, plan)
            except planner.PlanError as error:
                self.send_json(400, {"error": str(error)})
            except ApiError as error:
                self.send_json(error.status, {"error": str(error)})

    return Handler


def serve(db_path, port):
    """DB를 한 번 준비하고 서버를 만든다. 요청마다 DB를 열고 닫는다."""
    db.connect(db_path).close()
    return ThreadingHTTPServer((HOST, port), make_handler(db_path))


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
