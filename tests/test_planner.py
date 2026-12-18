"""겹침 검사, 회복 밤, 한 주 아침·저녁 루틴을 목업 DB로 확인한다."""

import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))

sys.path.insert(0, str(pathlib.Path(__file__).parent))

import db  # noqa: E402
import pg  # noqa: E402
import planner  # noqa: E402


class PlannerTest(unittest.TestCase):
    def setUp(self):
        self.conn = pg.fresh()
        self.addCleanup(self.conn.close)
        self.ids = {p["name"]: p["id"] for p in db.products(self.conn)}

    def plan(self, names, skin="dehydrated_oily"):
        return planner.make_plan(self.conn, [self.ids[n] for n in names], skin)

    def usage(self, plan, name):
        return next(u for u in plan["usage"] if u["name"] == name)

    def times_with(self, plan, name, slot):
        return {row["day"] for row in plan["schedule"] if any(s["name"] == name for s in row[slot]["steps"])}

    def days_with(self, plan, name):
        return self.times_with(plan, name, "AM") | self.times_with(plan, name, "PM")

    def test_avoid_pair_never_shares_a_day(self):
        plan = self.plan(["레티놀 0.3% 세럼", "AHA 7% 각질 토너"])
        self.assertEqual([(c["families"], c["severity"]) for c in plan["conflicts"]], [(["레티노이드", "AHA"], "avoid")])
        self.assertFalse(self.days_with(plan, "레티놀 0.3% 세럼") & self.days_with(plan, "AHA 7% 각질 토너"))

    def test_irritating_duplicate_is_reported_and_split(self):
        plan = self.plan(["BHA 0.5% 각질 클렌저", "BHA 2% 리퀴드", "약산성 폼 클렌저"])
        self.assertEqual([(d["family"], d["products"]) for d in plan["duplicates"]],
                         [("BHA", ["BHA 0.5% 각질 클렌저", "BHA 2% 리퀴드"])])
        bha_cleanser = self.times_with(plan, "BHA 0.5% 각질 클렌저", "PM")
        self.assertFalse(bha_cleanser & self.times_with(plan, "BHA 2% 리퀴드", "PM"))
        # BHA 클렌저를 쓰는 밤에는 기본 클렌저를 쉰다.
        self.assertFalse(bha_cleanser & self.times_with(plan, "약산성 폼 클렌저", "PM"))

    def test_gentle_duplicate_is_only_reported(self):
        plan = self.plan(["나이아신아마이드 10% 세럼", "오일프리 젤 크림"])
        self.assertEqual([d["family"] for d in plan["duplicates"]], ["나이아신아마이드"])
        self.assertEqual(plan["warnings"], [])

    def test_caution_pair_uses_different_times(self):
        plan = self.plan(["비타민C 15% 세럼", "AHA 7% 각질 토너"])
        self.assertEqual(plan["conflicts"][0]["severity"], "caution")
        self.assertEqual(self.usage(plan, "비타민C 15% 세럼")["slots"], ["AM"])
        self.assertEqual(self.usage(plan, "AHA 7% 각질 토너")["slots"], ["PM"])

    def test_skin_type_changes_frequency(self):
        oily = self.usage(self.plan(["AHA 7% 각질 토너"], "oily"), "AHA 7% 각질 토너")
        sensitive = self.usage(self.plan(["AHA 7% 각질 토너"], "sensitive"), "AHA 7% 각질 토너")
        self.assertEqual((oily["startPerWeek"], oily["targetPerWeek"]), (2, 3))
        self.assertIn("주 3회", oily["ramp"])
        self.assertEqual((sensitive["startPerWeek"], sensitive["targetPerWeek"], sensitive["ramp"]), (1, 1, ""))
        self.assertTrue(sensitive["notes"])

    def test_recovery_night_follows_a_strong_night(self):
        plan = self.plan(["레티놀 0.3% 세럼", "세라마이드 장벽 크림"], "oily")
        recovery = plan["recovery"]
        self.assertEqual((recovery["needed"], len(recovery["days"])), (1, 1))
        self.assertEqual(recovery["products"], ["세라마이드 장벽 크림"])
        self.assertEqual(recovery["productIds"], [self.ids["세라마이드 장벽 크림"]])
        for day in recovery["days"]:
            index = planner.DAYS.index(day)
            self.assertEqual(plan["schedule"][index]["PM"]["kind"], "recovery")
            self.assertEqual(plan["schedule"][index - 1]["PM"]["kind"], "active")
        self.assertEqual(plan["warnings"], [])

    def test_too_many_strong_products_warn_about_recovery(self):
        plan = self.plan(["레티놀 0.3% 세럼", "AHA 7% 각질 토너", "벤조일퍼옥사이드 2.5% 젤"], "sensitive")
        retinol = self.days_with(plan, "레티놀 0.3% 세럼")
        self.assertFalse(retinol & self.days_with(plan, "AHA 7% 각질 토너"))
        self.assertFalse(retinol & self.days_with(plan, "벤조일퍼옥사이드 2.5% 젤"))
        self.assertFalse(any("겹침을 피할" in w for w in plan["warnings"]))
        self.assertTrue(any("회복 밤" in w for w in plan["warnings"]))
        self.assertTrue(plan["recovery"]["missing"])

    def test_routine_without_strong_products_needs_no_recovery(self):
        plan = self.plan(["나이아신아마이드 10% 세럼", "약산성 폼 클렌저"])
        self.assertEqual((plan["recovery"]["needed"], plan["recovery"]["days"]), (0, []))
        self.assertEqual({row[slot]["kind"] for row in plan["schedule"] for slot in planner.SLOTS}, {"basic"})

    def test_kind_marks_times_with_irritating_products(self):
        plan = self.plan(["비타민C 15% 세럼", "약산성 폼 클렌저"])
        vitamin_c = self.times_with(plan, "비타민C 15% 세럼", "AM")
        for row in plan["schedule"]:
            self.assertEqual(row["AM"]["kind"], "active" if row["day"] in vitamin_c else "basic")
            self.assertEqual(row["PM"]["kind"], "basic")

    def test_sunscreen_is_morning_only(self):
        plan = self.plan(["약산성 폼 클렌저", "무기자차 선크림 SPF50"])
        for row in plan["schedule"]:
            self.assertEqual([s["name"] for s in row["AM"]["steps"]], ["약산성 폼 클렌저", "무기자차 선크림 SPF50"])
            self.assertEqual([s["name"] for s in row["PM"]["steps"]], ["약산성 폼 클렌저"])

    def test_active_toner_replaces_basic_toner_that_night(self):
        plan = self.plan(["AHA 7% 각질 토너", "병풀 수분 토너"])
        aha = self.times_with(plan, "AHA 7% 각질 토너", "PM")
        self.assertTrue(aha)
        self.assertFalse(aha & self.times_with(plan, "병풀 수분 토너", "PM"))
        self.assertEqual(len(self.times_with(plan, "병풀 수분 토너", "AM")), 7)

    def test_registered_product_keeps_its_percent(self):
        product_id, _ = db.add_product(self.conn, "내 브랜드", "고함량 세럼", "serum", "나이아신아마이드 20%, 글리세린")
        plan = planner.make_plan(self.conn, [product_id], "oily")
        self.assertEqual(plan["usage"][0]["keyActives"], [{"name": "나이아신아마이드", "percent": 20.0, "inferred": False}])

    def bare(self, name, category):
        """성분표 없이 제품명만 있는 제품을 넣는다(RDS의 지금 제품과 같은 꼴)."""
        return self.conn.execute("INSERT INTO products (brand, name, category, price, rating) "
                                 "VALUES ('시험', %s, %s, 10000, 4.5) RETURNING id", [name, category]).fetchone()["id"]

    def test_products_without_ingredient_list_are_judged_from_name(self):
        retinal = self.bare("레티날 300ppm 크림", "moisturizer")
        acids = self.bare("아하/바하 클래리파잉 토너", "toner")
        plan = planner.make_plan(self.conn, [retinal, acids], "sensitive")
        usage = {u["id"]: u for u in plan["usage"]}
        self.assertEqual(usage[retinal]["keyActives"], [{"name": "레티날", "percent": 0.03, "inferred": True}])
        self.assertEqual((usage[retinal]["slots"], usage[retinal]["startPerWeek"]), (["PM"], 2))
        self.assertIn("avoid", {c["severity"] for c in plan["conflicts"]})
        days = lambda pid: {r["day"] for r in plan["schedule"] for s in planner.SLOTS if any(x["id"] == pid for x in r[s]["steps"])}
        self.assertFalse(days(retinal) & days(acids))
        self.assertEqual(plan["recovery"]["needed"], 3)
        self.assertTrue(any("제품명에 적힌 성분만으로" in w for w in plan["warnings"]))

    def test_product_with_unknown_ingredients_is_flagged_not_called_safe(self):
        mystery = self.bare("지우개패드", "treatment")
        plan = planner.make_plan(self.conn, [mystery, self.ids["약산성 폼 클렌저"]], "oily")
        self.assertTrue(any("성분을 알 수 없는 제품 1개(지우개패드)" in w for w in plan["warnings"]))

    def test_my_choice_of_time_and_frequency_is_followed(self):
        retinol, cream = self.ids["레티놀 0.3% 세럼"], self.ids["세라마이드 장벽 크림"]
        plan = planner.make_plan(self.conn, [retinol, cream], "oily", {retinol: {"perWeek": 3}, cream: {"slots": ["PM"]}})
        usage = {u["id"]: u for u in plan["usage"]}
        self.assertEqual((usage[retinol]["startPerWeek"], len(usage[retinol]["days"]), usage[retinol]["ramp"]), (3, 3, ""))
        self.assertEqual(usage[retinol]["suggested"], {"slots": ["PM"], "perWeek": 2})
        self.assertTrue(usage[retinol]["custom"])
        self.assertEqual(usage[cream]["slots"], ["PM"])
        self.assertEqual([s["name"] for s in plan["schedule"][0]["AM"]["steps"]], [])
        self.assertEqual(plan["warnings"], [])

    def test_choices_against_advice_are_warned_not_refused(self):
        retinol, sun = self.ids["레티놀 0.3% 세럼"], self.ids["무기자차 선크림 SPF50"]
        plan = planner.make_plan(self.conn, [retinol, sun], "sensitive",
                                 {retinol: {"slots": ["AM", "PM"], "perWeek": 7}, sun: {"slots": ["PM"]}})
        text = " ".join(plan["warnings"])
        self.assertIn("저녁에 쓰는 것을 권합니다", text)
        self.assertIn("권장 상한 주 2회를 넘습니다", text)
        self.assertIn("선크림은 아침에 씁니다", text)

    def test_bad_choices_are_refused(self):
        retinol = self.ids["레티놀 0.3% 세럼"]
        for bad in ({retinol: {"slots": []}}, {retinol: {"slots": ["NOON"]}}, {retinol: {"perWeek": 8}},
                    {retinol: {"perWeek": True}}, {retinol: {"color": "red"}}, {999: {"perWeek": 2}}):
            with self.subTest(bad=bad):
                with self.assertRaises(planner.PlanError):
                    planner.make_plan(self.conn, [retinol], "oily", bad)

    def test_bad_input_is_refused(self):
        for ids, skin in (([1], "외계인"), ([999], "oily"), ([], "oily")):
            with self.subTest(ids=ids, skin=skin):
                with self.assertRaises(planner.PlanError):
                    planner.make_plan(self.conn, ids, skin)


if __name__ == "__main__":
    unittest.main()
