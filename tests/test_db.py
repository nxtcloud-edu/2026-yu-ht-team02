"""DB 스키마, 목업 데이터 적재, 전성분 읽기, 제품 직접 등록을 확인한다."""

import pathlib
import shutil
import sqlite3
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

    def product(self, name):
        return next(p for p in db.products(self.conn) if p["name"] == name)

    def test_seed_is_loaded(self):
        self.assertEqual(len(db.products(self.conn)), len(seed.PRODUCTS))
        self.assertEqual(len(db.conflict_rules(self.conn)), len(seed.CONFLICT_RULES))
        self.assertEqual(len(db.concerns(self.conn)), len(seed.CONCERNS))

    def test_product_has_percent_effects_and_shop_facts(self):
        retinol = self.product("레티놀 0.3% 세럼")
        self.assertEqual([(i["name"], i["percent"]) for i in retinol["ingredients"]],
                         [("레티놀", 0.3), ("세라마이드엔피", None), ("글리세린", None)])
        self.assertEqual([i["active"] for i in retinol["ingredients"]], [True, False, False])
        self.assertIn("주름개선", retinol["ingredients"][0]["effects"])
        self.assertEqual((retinol["price"], retinol["volumeMl"], retinol["custom"]), (28000, 30, False))

    def test_products_by_ids(self):
        self.assertEqual([p["id"] for p in db.products(self.conn, [3, 1])], [1, 3])
        self.assertEqual(db.products(self.conn, [999]), [])
        self.assertEqual(db.products(self.conn, []), [])

    def test_skin_types_and_limits(self):
        types = db.skin_types(self.conn)
        self.assertEqual([t["name"] for t in types], ["수부지", "건성", "지성", "민감성"])
        self.assertEqual(next(t for t in types if t["code"] == "sensitive")["recoveryNights"], 3)
        self.assertEqual(db.skin_limits(self.conn, "sensitive")["AHA"]["max_per_week"], 1)

    def test_concerns_list_needed_ingredients(self):
        acne = next(c for c in db.concerns(self.conn) if c["code"] == "acne")
        self.assertIn("살리실산", [i["name"] for i in acne["ingredients"]])
        self.assertTrue(all(i["why"] for i in acne["ingredients"]))

    def test_reconnect_does_not_seed_twice(self):
        folder = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder)
        db.connect(folder / "t.db").close()
        conn = db.connect(folder / "t.db")
        self.addCleanup(conn.close)
        self.assertEqual(len(db.products(conn)), len(seed.PRODUCTS))

    def test_old_db_file_is_refused_not_changed(self):
        folder = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder)
        old = sqlite3.connect(folder / "old.db")
        old.execute("CREATE TABLE products (id INTEGER PRIMARY KEY)")
        old.commit()
        old.close()
        with self.assertRaises(RuntimeError):
            db.connect(folder / "old.db")


class AddProductTest(unittest.TestCase):
    def setUp(self):
        self.conn = db.connect(":memory:")
        self.addCleanup(self.conn.close)

    def test_ingredient_list_is_split_with_percent(self):
        text = "정제수, 나이아신아마이드(20%), 1,2-헥산다이올,글리세린\n레티놀 0.1 %; 정제수"
        self.assertEqual(db.parse_ingredient_list(text), [
            ("정제수", None), ("나이아신아마이드", 20.0), ("1,2-헥산다이올", None), ("글리세린", None), ("레티놀", 0.1)])

    def test_names_and_inci_are_matched_and_unknown_kept(self):
        count = lambda: self.conn.execute("SELECT COUNT(*) FROM ingredients").fetchone()[0]
        before = count()
        product_id, unknown = db.add_product(self.conn, "내 브랜드", "테스트 세럼", "serum",
                                             "정제수, Niacinamide 10%, 글리세린, Glycerin, 테스트추출물")
        product = db.products(self.conn, [product_id])[0]
        self.assertEqual([(i["name"], i["percent"]) for i in product["ingredients"]],
                         [("정제수", None), ("나이아신아마이드", 10.0), ("글리세린", None), ("테스트추출물", None)])
        self.assertEqual(unknown, ["테스트추출물"])
        self.assertEqual(product["ingredients"][3]["family"], db.UNKNOWN_FAMILY)
        self.assertTrue(product["custom"])
        # 같은 모르는 성분을 다시 적어도 성분을 새로 만들지 않고, 모르는 성분으로 알린다.
        _, again = db.add_product(self.conn, "내 브랜드", "테스트 토너", "toner", "테스트추출물")
        self.assertEqual((again, count()), (["테스트추출물"], before + 1))

    def test_bad_values_are_refused(self):
        cases = [("", "a", "serum", "정제수"), ("a", "a", "mask", "정제수"),
                 ("a", "a", "serum", " , "), ("a", "a", "serum", "레티놀 150%")]
        for args in cases:
            with self.subTest(args=args):
                with self.assertRaises(db.DataError):
                    db.add_product(self.conn, *args)


if __name__ == "__main__":
    unittest.main()
