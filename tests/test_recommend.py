"""고민별 추천과 다섯 가지 정렬을 목업 DB로 확인한다."""

import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))

sys.path.insert(0, str(pathlib.Path(__file__).parent))

import db  # noqa: E402
import pg  # noqa: E402
import recommend  # noqa: E402


class RecommendTest(unittest.TestCase):
    def setUp(self):
        self.conn = pg.fresh()
        self.addCleanup(self.conn.close)

    def acne(self, sort):
        return recommend.recommend(self.conn, ["acne"], sort)["concerns"][0]

    def test_every_sort_keeps_its_order(self):
        for sort, key in recommend.SORT_KEYS.items():
            with self.subTest(sort=sort):
                products = self.acne(sort)["products"]
                self.assertEqual(products, sorted(products, key=key))

    def test_each_sort_puts_its_best_first(self):
        self.assertEqual(self.acne("percent")["products"][0]["name"], "나이아신아마이드 20% 세럼")
        self.assertEqual(self.acne("value")["products"][0]["name"], "BHA 0.5% 각질 클렌저")
        self.assertEqual(self.acne("reviews")["products"][0]["name"], "나이아신아마이드 10% 세럼")
        self.assertEqual(self.acne("rating")["products"][0]["rating"], 4.6)

    def test_only_products_with_needed_ingredients(self):
        concern = self.acne("score")
        needed = {i["name"] for i in concern["ingredients"]}
        self.assertLessEqual(len(concern["products"]), recommend.LIMIT)
        self.assertGreater(concern["total"], len(concern["products"]))
        for product in concern["products"]:
            self.assertTrue(product["matched"])
            self.assertLessEqual({m["name"] for m in product["matched"]}, needed)

    def test_registered_products_are_not_recommended(self):
        product_id, _ = db.add_product(self.conn, "내 브랜드", "내 BHA", "toner", "살리실산 2%")
        result = recommend.recommend(self.conn, ["pores"], "percent")
        self.assertNotIn(product_id, [p["id"] for c in result["concerns"] for p in c["products"]])

    def test_products_without_ingredient_list_are_recommended_from_name(self):
        bha = self.conn.execute("INSERT INTO products (brand, name, category, price, volume_ml, rating) "
                                "VALUES ('시험', '바하 모공 토너', 'toner', 10000, 100, 4.9) RETURNING id").fetchone()["id"]
        products = recommend.recommend(self.conn, ["pores"], "rating")["concerns"][0]["products"]
        found = next(p for p in products if p["id"] == bha)
        self.assertEqual(found["matched"], [{"name": "BHA", "percent": None, "inferred": True}])
        # 후기 수를 모르면 평균적으로 좋은순은 평점을 그대로 쓴다.
        self.assertEqual(found["score"], 4.9)

    def test_bad_input_is_refused(self):
        with self.assertRaises(recommend.RecommendError):
            recommend.recommend(self.conn, ["acne"], "cheapest")
        with self.assertRaises(recommend.RecommendError):
            recommend.recommend(self.conn, ["없는고민"])


if __name__ == "__main__":
    unittest.main()
