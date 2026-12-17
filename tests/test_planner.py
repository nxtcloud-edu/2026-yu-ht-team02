"""겹침 검사와 주간 계획을 목업 DB로 확인한다."""

import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))

import db  # noqa: E402
import planner  # noqa: E402


class PlannerTest(unittest.TestCase):
    def setUp(self):
        self.conn = db.connect(":memory:")
        self.addCleanup(self.conn.close)
        self.ids = {p["name"]: p["id"] for p in db.products(self.conn)}

    def plan(self, names, skin="combination"):
        return planner.make_plan(self.conn, [self.ids[n] for n in names], skin)

    def usage(self, plan, name):
        return next(u for u in plan["usage"] if u["name"] == name)

    def days_with(self, plan, name):
        return {row["day"] for row in plan["schedule"] for slot in planner.SLOTS
                if any(p["name"] == name for p in row[slot])}

    def test_retinol_and_aha_conflict_and_never_share_a_day(self):
        plan = self.plan(["레티놀 0.3% 세럼", "AHA 7% 각질 토너"])
        self.assertEqual([(c["families"], c["severity"]) for c in plan["conflicts"]], [(["레티노이드", "AHA"], "avoid")])
        self.assertFalse(self.days_with(plan, "레티놀 0.3% 세럼") & self.days_with(plan, "AHA 7% 각질 토너"))
        self.assertEqual(plan["warnings"], [])

    def test_same_family_in_two_products_is_a_duplicate(self):
        plan = self.plan(["BHA 각질 클렌저", "BHA 2% 리퀴드", "약산성 폼 클렌저"])
        self.assertEqual(plan["duplicates"], [{"family": "BHA", "products": ["BHA 각질 클렌저", "BHA 2% 리퀴드"]}])

    def test_caution_pair_is_kept_out_of_the_same_slot(self):
        plan = self.plan(["비타민C 15% 세럼", "AHA 7% 각질 토너"])
        self.assertEqual(plan["conflicts"][0]["severity"], "caution")
        self.assertEqual(self.usage(plan, "비타민C 15% 세럼")["slots"], ["AM"])
        self.assertEqual(self.usage(plan, "AHA 7% 각질 토너")["slots"], ["PM"])

    def test_sensitive_skin_lowers_frequency(self):
        normal = self.usage(self.plan(["AHA 7% 각질 토너"]), "AHA 7% 각질 토너")
        sensitive = self.usage(self.plan(["AHA 7% 각질 토너"], "sensitive"), "AHA 7% 각질 토너")
        self.assertEqual((normal["startPerWeek"], normal["targetPerWeek"]), (2, 3))
        self.assertEqual((sensitive["startPerWeek"], sensitive["targetPerWeek"]), (1, 1))
        self.assertTrue(sensitive["notes"])
        self.assertEqual(sensitive["ramp"], "")

    def test_basics_are_daily_and_sunscreen_is_morning_only(self):
        plan = self.plan(["약산성 폼 클렌저", "무기자차 선크림 SPF50"])
        for row in plan["schedule"]:
            self.assertEqual([p["name"] for p in row["AM"]], ["약산성 폼 클렌저", "무기자차 선크림 SPF50"])
            self.assertEqual([p["name"] for p in row["PM"]], ["약산성 폼 클렌저"])

    def test_week_is_spread_and_ordered_by_category(self):
        plan = self.plan(["레티놀 0.3% 세럼", "세라마이드 장벽 크림"])
        self.assertEqual(self.usage(plan, "레티놀 0.3% 세럼")["days"], ["월", "금"])
        self.assertIn("주 5회", self.usage(plan, "레티놀 0.3% 세럼")["ramp"])
        monday = plan["schedule"][0]["PM"]
        self.assertEqual([p["name"] for p in monday], ["레티놀 0.3% 세럼", "세라마이드 장벽 크림"])

    def test_many_strong_actives_are_spread_without_clashes(self):
        plan = self.plan(["레티놀 0.3% 세럼", "AHA 7% 각질 토너", "벤조일퍼옥사이드 2.5% 젤"])
        retinol = self.days_with(plan, "레티놀 0.3% 세럼")
        self.assertFalse(retinol & self.days_with(plan, "AHA 7% 각질 토너"))
        self.assertFalse(retinol & self.days_with(plan, "벤조일퍼옥사이드 2.5% 젤"))

    def test_bad_input_is_refused(self):
        with self.assertRaises(planner.PlanError):
            planner.make_plan(self.conn, [1], "외계인")
        with self.assertRaises(planner.PlanError):
            planner.make_plan(self.conn, [999], "oily")


if __name__ == "__main__":
    unittest.main()
