"""API 서버를 임시 DB와 임시 사진 폴더로 띄워 요청과 응답을 확인한다."""

import json
import pathlib
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))

sys.path.insert(0, str(pathlib.Path(__file__).parent))

import db  # noqa: E402
import pg  # noqa: E402
import seed  # noqa: E402
import server  # noqa: E402

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 24


class ServerTest(unittest.TestCase):
    def setUp(self):
        pg.fresh().close()
        pool = db.make_pool(pg.database(), max_size=3)
        self.addCleanup(pool.close)
        folder = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder)
        self.uploads = folder / "uploads"
        # 화면 빌드(web/dist) 대신 쓰는 작은 빌드 폴더.
        self.web = folder / "dist"
        (self.web / "assets").mkdir(parents=True)
        (self.web / "index.html").write_text("<!doctype html><div id=root></div>", encoding="utf-8")
        (self.web / "assets" / "index-abc123.js").write_text("console.log(1)", encoding="utf-8")
        (self.web / "assets" / "index-abc123.css").write_text("body{}", encoding="utf-8")
        self.http = server.serve(pool, 0, self.uploads, self.web)
        self.base = f"http://127.0.0.1:{self.http.server_address[1]}"
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        self.addCleanup(self.http.server_close)
        self.addCleanup(self.http.shutdown)

    def call(self, method, path, body=None, raw=None, kind=None):
        data = raw if raw is not None else (json.dumps(body).encode("utf-8") if body is not None else None)
        headers = {"Content-Type": kind or "application/json"} if data is not None else {}
        request = urllib.request.Request(self.base + path, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(request) as response:
                return response.status, json.loads(response.read())
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read())

    def product_ids(self, *names):
        return [p["id"] for p in self.call("GET", "/api/products")[1]["products"] if p["name"] in names]

    def test_lists(self):
        status, body = self.call("GET", "/api/skin-types")
        self.assertEqual((status, [s["name"] for s in body["skinTypes"]]), (200, ["수부지", "건성", "지성", "민감성"]))
        status, body = self.call("GET", "/api/concerns")
        self.assertEqual(status, 200)
        self.assertIn("acne", [c["code"] for c in body["concerns"]])
        self.assertEqual([s["code"] for s in body["sorts"]], ["score", "percent", "value", "rating", "reviews"])
        status, body = self.call("GET", "/api/products")
        self.assertTrue(all(p["ingredients"] for p in body["products"]))

    def test_plan(self):
        ids = self.product_ids("레티놀 0.3% 세럼", "AHA 7% 각질 토너", "세라마이드 장벽 크림")
        status, body = self.call("POST", "/api/plan", {"productIds": ids, "skinType": "dehydrated_oily"})
        self.assertEqual(status, 200)
        self.assertEqual(body["conflicts"][0]["severity"], "avoid")
        self.assertEqual(len(body["schedule"]), 7)
        self.assertEqual(set(body["schedule"][0]), {"day", "AM", "PM"})
        self.assertEqual(body["recovery"]["needed"], 2)
        self.assertTrue(body["disclaimer"])

    def test_plan_follows_my_routine_choices(self):
        retinol = self.product_ids("레티놀 0.3% 세럼")[0]
        status, body = self.call("POST", "/api/plan", {"productIds": [retinol], "skinType": "oily",
                                                        "overrides": {str(retinol): {"perWeek": 3}}})
        self.assertEqual((status, body["usage"][0]["startPerWeek"], body["usage"][0]["custom"]), (200, 3, True))
        for bad in ({"x": {"perWeek": 3}}, [1], {str(retinol): {"perWeek": 9}}):
            with self.subTest(bad=bad):
                self.assertEqual(self.call("POST", "/api/plan", {"productIds": [retinol], "skinType": "oily",
                                                                  "overrides": bad})[0], 400)

    def test_recommendations(self):
        status, body = self.call("GET", "/api/recommendations?concerns=acne,dryness&sort=value")
        self.assertEqual((status, body["sort"]), (200, "value"))
        self.assertEqual([c["code"] for c in body["concerns"]], ["acne", "dryness"])
        self.assertEqual(self.call("GET", "/api/recommendations")[1]["concerns"], [])
        self.assertEqual(self.call("GET", "/api/recommendations?concerns=acne&sort=x")[0], 400)

    def test_photo_then_register_product(self):
        status, photo = self.call("POST", "/api/photos", raw=PNG, kind="image/png")
        self.assertEqual(status, 201)
        with urllib.request.urlopen(self.base + photo["url"]) as response:
            self.assertEqual((response.headers["Content-Type"], response.read()), ("image/png", PNG))
        status, body = self.call("POST", "/api/products", {
            "brand": "내 브랜드", "name": "테스트 세럼", "category": "serum",
            "ingredients": "정제수, 나이아신아마이드 20%, Glycerin, 테스트추출물", "photo": photo["photo"],
            "manufacturer": "한국콜마"})
        self.assertEqual(status, 201)
        self.assertEqual(body["product"]["manufacturer"], "한국콜마")
        self.assertEqual(body["unknown"], ["테스트추출물"])
        self.assertEqual(body["product"]["photo"], photo["url"])
        self.assertEqual(body["product"]["ingredients"][1]["percent"], 20.0)
        self.assertIn(body["product"]["id"], [p["id"] for p in self.call("GET", "/api/products")[1]["products"]])

    def test_bad_photos(self):
        self.assertEqual(self.call("POST", "/api/photos", raw=PNG, kind="text/plain")[0], 400)
        self.assertEqual(self.call("POST", "/api/photos", raw=b"not a png", kind="image/png")[0], 400)
        with mock.patch.object(server, "MAX_PHOTO_BYTES", 10):
            self.assertEqual(self.call("POST", "/api/photos", raw=PNG, kind="image/png")[0], 413)
        self.assertEqual(list(self.uploads.iterdir()), [])

    def test_registering_an_existing_product_answers_409_with_its_id(self):
        existing = next(p for p in self.call("GET", "/api/products")[1]["products"] if p["name"] == "레티놀 0.3% 세럼")
        status, body = self.call("POST", "/api/products", {
            "brand": existing["brand"], "name": existing["name"], "category": "serum", "ingredients": "정제수"})
        self.assertEqual((status, body["productId"]), (409, existing["id"]))
        self.assertEqual(len(self.call("GET", "/api/products")[1]["products"]), len(seed.PRODUCTS))

    def test_bad_products(self):
        base = {"brand": "a", "name": "b", "category": "serum", "ingredients": "정제수"}
        self.assertEqual(self.call("POST", "/api/products", {**base, "brand": ""})[0], 400)
        self.assertEqual(self.call("POST", "/api/products", {**base, "category": "mask"})[0], 400)
        self.assertEqual(self.call("POST", "/api/products", {**base, "photo": "0123456789abcdef.png"})[0], 400)
        self.assertEqual(self.call("POST", "/api/products", {**base, "photo": "../server.py"})[0], 400)

    def test_screen_files_are_served(self):
        cases = (("/", "text/html", "no-cache"), ("/routine/3", "text/html", "no-cache"),
                 ("/assets/index-abc123.js", "text/javascript", "immutable"),
                 ("/assets/index-abc123.css", "text/css", "immutable"))
        for path, kind, cache in cases:
            with self.subTest(path=path):
                with urllib.request.urlopen(self.base + path) as response:
                    self.assertTrue(response.headers["Content-Type"].startswith(kind))
                    self.assertIn(cache, response.headers["Cache-Control"])
                    self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(self.call("GET", "/assets/missing.js")[0], 404)

    def test_missing_build(self):
        (self.web / "index.html").unlink()
        status, body = self.call("GET", "/")
        self.assertEqual(status, 503)
        self.assertIn("npm run build", body["error"])

    def test_unexpected_error_is_json(self):
        with mock.patch.object(server.db, "skin_types", side_effect=RuntimeError("boom")), \
                self.assertLogs("skinary", level="ERROR"):
            status, body = self.call("GET", "/api/skin-types")
        self.assertEqual(status, 500)
        self.assertNotIn("boom", body["error"])

    def test_bad_requests(self):
        self.assertEqual(self.call("POST", "/api/plan", {"productIds": "1", "skinType": "oily"})[0], 400)
        self.assertEqual(self.call("POST", "/api/plan", {"productIds": [True], "skinType": "oily"})[0], 400)
        self.assertEqual(self.call("POST", "/api/plan", {"productIds": list(range(100)), "skinType": "oily"})[0], 400)
        self.assertEqual(self.call("POST", "/api/plan", {"productIds": [1], "skinType": "x"})[0], 400)
        self.assertEqual(self.call("POST", "/api/plan", {"productIds": [999], "skinType": "oily"})[0], 400)
        self.assertEqual(self.call("POST", "/api/plan", raw=b"\xff\xfe", kind="application/json")[0], 400)
        with mock.patch.object(server, "MAX_JSON_BYTES", 10):
            self.assertEqual(self.call("POST", "/api/plan", {"productIds": [1, 2, 3], "skinType": "oily"})[0], 413)
        self.assertEqual(self.call("GET", "/api/nope")[0], 404)
        self.assertEqual(self.call("GET", "/static/../server.py")[0], 404)
        self.assertEqual(self.call("GET", "/../server.py")[0], 404)
        self.assertEqual(self.call("GET", "/uploads/../server.py")[0], 404)


if __name__ == "__main__":
    unittest.main()
