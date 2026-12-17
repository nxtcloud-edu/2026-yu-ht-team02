"""목업 데이터 적재, 조회, 전성분 읽기, 제품 직접 등록을 임시 PostgreSQL DB로 확인한다."""

import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
sys.path.insert(0, str(pathlib.Path(__file__).parent))

import db  # noqa: E402
import pg  # noqa: E402
import seed  # noqa: E402


class DbTest(unittest.TestCase):
    def setUp(self):
        self.conn = pg.fresh()
        self.addCleanup(self.conn.close)

    def product(self, name):
        return next(p for p in db.products(self.conn) if p["name"] == name)

    def test_seed_is_loaded_once(self):
        self.assertEqual(len(db.products(self.conn)), len(seed.PRODUCTS))
        self.assertEqual(len(db.conflict_rules(self.conn)), len(seed.CONFLICT_RULES))
        self.assertEqual(len(db.concerns(self.conn)), len(seed.CONCERNS))
        self.assertFalse(db.seed_app(self.conn))
        self.assertEqual(len(db.products(self.conn)), len(seed.PRODUCTS))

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

    def test_concerns_list_needed_ingredients_in_order(self):
        concerns = db.concerns(self.conn)
        self.assertEqual([c["code"] for c in concerns], [code for code, _, _ in seed.CONCERNS])
        acne = concerns[0]
        self.assertEqual([i["name"] for i in acne["ingredients"]], [name for name, _ in seed.CONCERNS[0][2]])
        self.assertTrue(all(i["why"] for i in acne["ingredients"]))


class AddProductTest(unittest.TestCase):
    def setUp(self):
        self.conn = pg.fresh()
        self.addCleanup(self.conn.close)

    def count(self):
        return self.conn.execute("SELECT count(*) AS n FROM ingredients").fetchone()["n"]

    def test_ingredient_list_is_split_with_percent(self):
        text = "정제수, 나이아신아마이드(20%), 1,2-헥산다이올,글리세린\n레티놀 0.1 %; 정제수"
        self.assertEqual(db.parse_ingredient_list(text), [
            ("정제수", None), ("나이아신아마이드", 20.0), ("1,2-헥산다이올", None), ("글리세린", None), ("레티놀", 0.1)])

    def test_names_and_inci_are_matched_and_unknown_kept(self):
        before = self.count()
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
        self.assertEqual((again, self.count()), (["테스트추출물"], before + 1))

    def test_same_brand_and_name_is_not_registered_twice(self):
        existing = self.conn.execute("SELECT id FROM products WHERE name = '레티놀 0.3% 세럼'").fetchone()["id"]
        # 띄어쓰기와 대소문자가 달라도 같은 제품이다.
        with self.assertRaises(db.DuplicateProduct) as caught:
            db.add_product(self.conn, "샘플 더마", "레티놀 0.3%세럼", "serum", "레티놀 0.3%")
        self.assertEqual(caught.exception.product_id, existing)
        first, _ = db.add_product(self.conn, "내 브랜드", "내 세럼", "serum", "정제수")
        with self.assertRaises(db.DuplicateProduct) as again:
            db.add_product(self.conn, "내 브랜드", "내 세럼", "toner", "글리세린")
        self.assertEqual(again.exception.product_id, first)
        # 브랜드가 다르면 다른 제품이다.
        db.add_product(self.conn, "다른 브랜드", "내 세럼", "serum", "정제수")
        self.assertEqual(len(db.products(self.conn)), len(seed.PRODUCTS) + 2)

    def test_manufacturer_is_saved_or_left_unknown(self):
        made, _ = db.add_product(self.conn, "내 브랜드", "제조사 있는 세럼", "serum", "정제수", manufacturer="  코스맥스  ")
        blank, _ = db.add_product(self.conn, "내 브랜드", "제조사 없는 세럼", "serum", "정제수", manufacturer="   ")
        found = {p["id"]: p["manufacturer"] for p in db.products(self.conn, [made, blank])}
        self.assertEqual(found, {made: "코스맥스", blank: None})
        self.assertTrue(all(p["manufacturer"] is None for p in db.products(self.conn) if not p["custom"]))
        with self.assertRaises(db.DataError):
            db.add_product(self.conn, "내 브랜드", "긴 제조사", "serum", "정제수", manufacturer="가" * 81)

    def test_product_without_ingredient_list_gets_ingredients_from_name(self):
        product_id = self.conn.execute("INSERT INTO products (brand, name, category) "
                                       "VALUES ('시험', '레티날 300ppm 크림', 'moisturizer') RETURNING id").fetchone()["id"]
        product = db.products(self.conn, [product_id])[0]
        self.assertEqual([(i["name"], i["percent"], i["active"], i["inferred"]) for i in product["ingredients"]],
                         [("레티날", 0.03, True, True)])
        # 성분표가 있는 제품은 추정하지 않는다.
        retinol = next(p for p in db.products(self.conn) if p["name"] == "레티놀 0.3% 세럼")
        self.assertFalse(any(i["inferred"] for i in retinol["ingredients"]))

    def test_bad_values_are_refused_and_nothing_is_saved(self):
        cases = [("", "a", "serum", "정제수"), ("a", "a", "mask", "정제수"),
                 ("a", "a", "serum", " , "), ("a", "a", "serum", "레티놀 150%")]
        for args in cases:
            with self.subTest(args=args):
                with self.assertRaises(db.DataError):
                    db.add_product(self.conn, *args)
        self.assertEqual(len(db.products(self.conn)), len(seed.PRODUCTS))


if __name__ == "__main__":
    unittest.main()
