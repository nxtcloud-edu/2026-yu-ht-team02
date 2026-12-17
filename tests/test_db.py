"""DB 스키마와 목업 데이터 적재를 확인한다."""

import pathlib
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))

import db  # noqa: E402
import seed  # noqa: E402


class DbTest(unittest.TestCase):
    def setUp(self):
        self.conn = db.connect(":memory:")
        self.addCleanup(self.conn.close)

    def test_seed_is_loaded(self):
        self.assertEqual(len(db.products(self.conn)), len(seed.PRODUCTS))
        self.assertEqual(len(db.conflict_rules(self.conn)), len(seed.CONFLICT_RULES))

    def test_product_has_ingredients_in_label_order(self):
        retinol = next(p for p in db.products(self.conn) if p["name"] == "레티놀 0.3% 세럼")
        self.assertEqual([i["name"] for i in retinol["ingredients"]], ["레티놀", "세라마이드엔피", "글리세린"])
        self.assertEqual([i["active"] for i in retinol["ingredients"]], [True, False, False])

    def test_products_by_ids(self):
        self.assertEqual([p["id"] for p in db.products(self.conn, [3, 1])], [1, 3])
        self.assertEqual(db.products(self.conn, [999]), [])

    def test_skin_limits(self):
        self.assertEqual(db.skin_limits(self.conn, "sensitive")["AHA"]["max_per_week"], 1)
        self.assertEqual(db.skin_limits(self.conn, "combination"), {})

    def test_reconnect_does_not_seed_twice(self):
        folder = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder)
        db.connect(folder / "t.db").close()
        conn = db.connect(folder / "t.db")
        self.addCleanup(conn.close)
        self.assertEqual(len(db.products(conn)), len(seed.PRODUCTS))


if __name__ == "__main__":
    unittest.main()
