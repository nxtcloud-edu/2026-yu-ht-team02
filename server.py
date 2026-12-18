"""Skinary 로컬 서버. JSON API와 React 빌드 화면(web/dist), 올린 사진(uploads/)을 낸다.

실행: python migrate.py && (cd web && npm run build) && python server.py   → http://127.0.0.1:8800
DB는 PostgreSQL이다. 접속 정보는 .env에서 읽는다(.env.example 참고). 서버는 내 컴퓨터(127.0.0.1)에서만 연다.
화면을 고치는 동안에는 web/에서 npm run dev로 개발 서버를 쓴다. 그 서버가 /api와 /uploads를 이 서버로 넘긴다.

API
  GET  /api/skin-types        피부 타입 목록
  GET  /api/concerns          피부 고민과 필요한 성분, 추천 정렬 방법
  GET  /api/products          제품과 성분(함량, 효과)
  POST /api/products          제품 직접 등록 {"brand", "name", "category", "ingredients", "photo"}
  POST /api/photos            제품 사진 올리기. 본문이 그림 파일이다
  POST /api/plan              {"productIds", "skinType"} → 겹침, 회복 밤, 한 주 아침·저녁 루틴
  GET  /api/recommendations   ?concerns=acne,pores&sort=score → 고민별 추천 제품
  GET  /api/ingredients       DB의 성분과 효과, 그 성분이 필요한 피부 고민
  POST /api/routine/suggest   {"skinType", "concerns", "ingredients", "steps"} → 비어 있는 단계의 추천 제품과 위험한 성분 조합(AI + 규칙)
"""

import json
import logging
import os
import pathlib
import re
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import db
import migrate
import planner
import recommend
import routine

ROOT = pathlib.Path(__file__).parent
WEB = ROOT / "web" / "dist"
UPLOADS = ROOT / "uploads"
WEB_TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
             ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png",
             ".ico": "image/x-icon", ".woff2": "font/woff2", ".json": "application/json; charset=utf-8"}
# Vite가 assets/ 아래에 내는 파일은 이름에 내용 해시가 붙어 있어 오래 캐시해도 된다. index.html은 매번 새로 읽는다.
HASHED_CACHE = "public, max-age=31536000, immutable"
NO_CACHE = "no-cache"
NO_BUILD = "화면 빌드(web/dist)가 없습니다. web 폴더에서 npm run build를 먼저 실행하세요."
PHOTO_TYPES = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp"}
PHOTO_NAME = re.compile(r"[0-9a-f]{16}\.(png|jpg|webp)")
MAX_PHOTO_BYTES = 5_000_000
MAX_JSON_BYTES = 1_000_000
MAX_PLAN_PRODUCTS = 60
MAX_ROUTINE_PICKS = 20   # 루틴 만들기에서 한 번에 받는 고민·성분 수의 상한
PHOTO_MESSAGE = ("사진을 저장했습니다. 사진에서 성분을 읽는 기능은 아직 없습니다(AI 연동 단계에서 붙입니다). "
                 "아래에 브랜드, 제품명, 전성분을 적어 등록해 주세요.")
HOST = "127.0.0.1"
log = logging.getLogger("skinary")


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


def make_handler(pool, uploads, web):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send_body(self, status, data, content_type, cache=NO_CACHE):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", cache)
            # 브라우저가 Content-Type을 짐작해 바꾸지 않게 한다(올린 사진을 스크립트로 읽는 일을 막는다).
            self.send_header("X-Content-Type-Options", "nosniff")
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
            length = self.body_length()
            if length > MAX_JSON_BYTES:
                self.close_connection = True   # 읽지 않은 본문이 다음 요청으로 섞이지 않게 연결을 닫는다
                raise ApiError(413, f"요청은 {MAX_JSON_BYTES // 1_000_000}MB까지입니다.")
            try:
                body = json.loads(self.rfile.read(length) or b"{}")
            except (json.JSONDecodeError, UnicodeDecodeError):
                raise ApiError(400, "JSON이 아닙니다.")
            if not isinstance(body, dict):
                raise ApiError(400, "JSON 객체를 보냅니다.")
            return body

        def serve_web(self, path):
            """React 빌드 파일을 낸다. 파일이 아닌 주소는 index.html을 내서 화면이 주소를 처리하게 한다."""
            root = web.resolve()
            index = root / "index.html"
            if not index.is_file():
                raise ApiError(503, NO_BUILD)
            file = (root / path.lstrip("/")).resolve()
            # 빌드 폴더 밖의 파일은 내지 않는다.
            if root != file and root not in file.parents:
                raise ApiError(404, "없는 주소입니다.")
            if file.is_file() and file.suffix in WEB_TYPES:
                hashed = (root / "assets") in file.parents
                return self.send_body(200, file.read_bytes(), WEB_TYPES[file.suffix],
                                      HASHED_CACHE if hashed else NO_CACHE)
            if file.suffix:   # 없는 파일(.js, .png 등)에 화면을 내면 브라우저가 헷갈린다
                raise ApiError(404, "없는 파일입니다.")
            self.send_body(200, index.read_bytes(), WEB_TYPES[".html"])

        def serve_photo(self, name):
            if not PHOTO_NAME.fullmatch(name) or not (uploads / name).is_file():
                raise ApiError(404, "없는 사진입니다.")
            kind = next(k for k, suffix in PHOTO_TYPES.items() if name.endswith(suffix))
            self.send_body(200, (uploads / name).read_bytes(), kind, HASHED_CACHE)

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
            with pool.connection() as conn:
                product_id, unknown = db.add_product(conn, body.get("brand"), body.get("name"), body.get("category"),
                                                     body.get("ingredients"), photo, body.get("manufacturer"))
                product = db.products(conn, [product_id])[0]
            self.send_json(201, {"product": product, "unknown": unknown})

        def suggest_routine(self):
            body = self.read_json()
            concerns, ingredients = body.get("concerns", []), body.get("ingredients", [])
            steps = body.get("steps", {})
            if not (isinstance(concerns, list) and isinstance(ingredients, list)
                    and all(isinstance(x, str) for x in [*concerns, *ingredients])):
                raise ApiError(400, "concerns와 ingredients는 글자 목록입니다.")
            if len(concerns) > MAX_ROUTINE_PICKS or len(ingredients) > MAX_ROUTINE_PICKS:
                raise ApiError(400, f"고민과 성분은 각각 {MAX_ROUTINE_PICKS}개까지 고릅니다.")
            if not isinstance(steps, dict) or not all(
                    isinstance(k, str) and isinstance(v, int) and not isinstance(v, bool) for k, v in steps.items()):
                raise ApiError(400, "steps는 {단계: 제품 번호}입니다.")
            with pool.connection() as conn:
                return self.send_json(200, routine.suggest(
                    conn, str(body.get("skinType") or ""), list(dict.fromkeys(concerns)),
                    list(dict.fromkeys(ingredients)), steps))
        def route_get(self, path, query):
            if path == "/api/skin-types":
                with pool.connection() as conn:
                    return self.send_json(200, {"skinTypes": db.skin_types(conn)})
            if path == "/api/concerns":
                sorts = [{"code": code, "name": name} for code, name in recommend.SORTS.items()]
                with pool.connection() as conn:
                    return self.send_json(200, {"concerns": db.concerns(conn), "sorts": sorts})
            if path == "/api/products":
                with pool.connection() as conn:
                    return self.send_json(200, {"products": db.products(conn)})
            if path == "/api/ingredients":
                with pool.connection() as conn:
                    return self.send_json(200, {"ingredients": db.ingredients(conn)})
            if path == "/api/recommendations":
                query = parse_qs(query)
                codes = [c for c in ",".join(query.get("concerns", [])).split(",") if c]
                sort = query.get("sort", ["score"])[0]
                with pool.connection() as conn:
                    return self.send_json(200, recommend.recommend(conn, codes, sort))
            if path.startswith("/uploads/"):
                return self.serve_photo(path.removeprefix("/uploads/"))
            if path.startswith("/api/"):
                raise ApiError(404, "없는 주소입니다.")
            return self.serve_web(path)

        def route_post(self, path, query):
            if path == "/api/plan":
                body = self.read_json()
                ids = body.get("productIds")
                # bool도 int의 한 종류라서 따로 뺀다.
                if not isinstance(ids, list) or not all(isinstance(i, int) and not isinstance(i, bool) for i in ids):
                    raise ApiError(400, "productIds는 숫자 목록입니다.")
                if len(ids) > MAX_PLAN_PRODUCTS:
                    raise ApiError(400, f"제품은 {MAX_PLAN_PRODUCTS}개까지 고릅니다.")
                # 내 루틴에서 정한 제품별 때와 횟수. JSON의 키는 글자이므로 제품 번호(숫자)로 바꾼다.
                raw = body.get("overrides") or {}
                if not isinstance(raw, dict) or not all(isinstance(k, str) and k.isdigit() for k in raw):
                    raise ApiError(400, "overrides는 {제품 번호: {slots, perWeek}} 꼴입니다.")
                overrides = {int(k): v for k, v in raw.items()}
                with pool.connection() as conn:
                    return self.send_json(200, planner.make_plan(conn, ids, str(body.get("skinType") or ""), overrides))
            if path == "/api/routine/suggest":
                return self.suggest_routine()
            if path == "/api/products":
                return self.register_product()
            if path == "/api/photos":
                return self.save_photo()
            raise ApiError(404, "없는 주소입니다.")

        def answer(self, route):
            """요청을 처리한다. 입력 오류는 400, 그 밖의 예상하지 못한 오류는 기록을 남기고 500으로 답한다."""
            parsed = urlparse(self.path)
            try:
                route(parsed.path, parsed.query)
            except db.DuplicateProduct as error:
                # 이미 있는 제품의 번호를 같이 알려서, 화면이 그 제품을 그대로 넣게 한다.
                self.send_json(409, {"error": str(error), "productId": error.product_id})
            except (recommend.RecommendError, planner.PlanError, routine.RoutineError, db.DataError) as error:
                self.send_json(400, {"error": str(error)})
            except ApiError as error:
                self.send_json(error.status, {"error": str(error)})
            except (BrokenPipeError, ConnectionResetError):
                pass   # 브라우저가 응답을 받기 전에 연결을 끊었다
            except Exception:
                log.exception("%s %s 처리 중 오류", self.command, parsed.path)
                self.close_connection = True
                self.send_json(500, {"error": "서버 오류입니다. 잠시 뒤 다시 시도하세요."})

        def do_GET(self):
            self.answer(self.route_get)

        def do_POST(self):
            self.answer(self.route_post)

    return Handler


def serve(pool, port, uploads=UPLOADS, web=WEB):
    """사진 폴더를 준비하고 서버를 만든다. 요청마다 pool에서 DB 연결을 빌려 쓴다."""
    uploads = pathlib.Path(uploads)
    uploads.mkdir(parents=True, exist_ok=True)
    return ThreadingHTTPServer((HOST, port), make_handler(pool, uploads, pathlib.Path(web)))


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    db.load_env()
    port = int(os.environ.get("SKINARY_PORT", "8800"))
    pool = db.make_pool()
    # 표 형식이 코드와 다르면 켜지 않는다. 표를 만들고 바꾸는 일은 migrate.py가 한다.
    with pool.connection() as conn:
        waiting = migrate.pending(conn)
    if waiting:
        pool.close()
        raise SystemExit(f"적용하지 않은 마이그레이션이 있습니다: {', '.join(waiting)}. python migrate.py를 먼저 실행하세요.")
    server = serve(pool, port)
    if not (WEB / "index.html").is_file():
        log.warning(NO_BUILD)
    print(f"Skinary: http://{HOST}:{port}  (끝내려면 Ctrl+C)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        pool.close()


if __name__ == "__main__":
    main()
