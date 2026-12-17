"""API 서버를 임시 DB로 띄워 요청과 응답을 확인한다."""

import json
import pathlib
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))

import server  # noqa: E402


class ServerTest(unittest.TestCase):
    def setUp(self):
        folder = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder)
        self.http = server.serve(folder / "test.db", 0)
        self.base = f"http://127.0.0.1:{self.http.server_address[1]}"
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        self.addCleanup(self.http.server_close)
        self.addCleanup(self.http.shutdown)

    def call(self, method, path, body=None):
        data = json.dumps(body).encode("utf-8") if body is not None else None
        request = urllib.request.Request(self.base + path, data=data, method=method,
                                         headers={"Content-Type": "application/json"} if data else {})
        try:
            with urllib.request.urlopen(request) as response:
                return response.status, json.loads(response.read())
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read())

    def test_lists(self):
        status, body = self.call("GET", "/api/skin-types")
        self.assertEqual((status, [s["code"] for s in body["skinTypes"]]), (200, ["oily", "dry", "combination", "sensitive"]))
        status, body = self.call("GET", "/api/products")
        self.assertEqual(status, 200)
        self.assertTrue(all(p["ingredients"] for p in body["products"]))

    def test_plan(self):
        ids = [p["id"] for p in self.call("GET", "/api/products")[1]["products"]
               if p["name"] in ("레티놀 0.3% 세럼", "AHA 7% 각질 토너")]
        status, body = self.call("POST", "/api/plan", {"productIds": ids, "skinType": "oily"})
        self.assertEqual(status, 200)
        self.assertEqual(body["conflicts"][0]["severity"], "avoid")
        self.assertEqual(len(body["schedule"]), 7)
        self.assertTrue(body["disclaimer"])

    def test_screen_files_are_served(self):
        for path, kind in (("/", "text/html"), ("/static/app.js", "text/javascript"), ("/static/style.css", "text/css")):
            with self.subTest(path=path):
                with urllib.request.urlopen(self.base + path) as response:
                    self.assertEqual(response.status, 200)
                    self.assertTrue(response.headers["Content-Type"].startswith(kind))

    def test_bad_requests(self):
        self.assertEqual(self.call("POST", "/api/plan", {"productIds": "1", "skinType": "oily"})[0], 400)
        self.assertEqual(self.call("POST", "/api/plan", {"productIds": [1], "skinType": "x"})[0], 400)
        self.assertEqual(self.call("POST", "/api/plan", {"productIds": [999], "skinType": "oily"})[0], 400)
        self.assertEqual(self.call("GET", "/api/nope")[0], 404)
        self.assertEqual(self.call("GET", "/static/../server.py")[0], 404)


if __name__ == "__main__":
    unittest.main()
