"""요일·낮밤 지정과 배치를 DB 없이 확인한다: 입력 확인(check_overrides), 덮어쓰기(apply_override), 요일 고정 배치(arrange_week)."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
import planner  # noqa: E402


def product(pid, category="serum", families=(), irritation=0):
    return {"id": pid, "name": f"제품{pid}", "category": category, "families": list(families), "irritation": irritation,
            "ingredients": [], "custom": False}


def usage(pid, slots=("PM",), start=2, target=2, strong=False, irritation=0, families=(), category="serum"):
    p = product(pid, category, families, irritation)
    return planner.apply_override({"product": p, "irritation": irritation, "strong": strong, "notes": [],
                                   "slots": list(slots), "start": start, "target": target}, None)


class CheckOverridesTest(unittest.TestCase):
    def check(self, value, ids=frozenset({1})):
        return planner.check_overrides({1: value}, set(ids))

    def test_days_are_sorted_and_set_the_count(self):
        out = self.check({"days": [4, 0, 2]})[1]
        self.assertEqual((out["days"], out["perWeek"]), ([0, 2, 4], 3))

    def test_days_win_over_perweek_when_they_disagree(self):
        out = self.check({"days": [1, 5], "perWeek": 6})[1]
        self.assertEqual(out["perWeek"], 2)

    def test_days_are_optional_and_old_shape_still_works(self):
        out = self.check({"slots": ["PM"], "perWeek": 3})[1]
        self.assertEqual((out["days"], out["perWeek"], out["slots"]), (None, 3, ["PM"]))

    def test_bad_days_are_refused(self):
        for bad in ([], [7], [-1], [1, 1], ["1"], [True], "월", 3, [1.5]):
            with self.subTest(days=bad):
                with self.assertRaises(planner.PlanError):
                    self.check({"days": bad})

    def test_unknown_key_and_unknown_product_are_refused(self):
        with self.assertRaises(planner.PlanError):
            self.check({"weekdays": [1]})
        with self.assertRaises(planner.PlanError):
            planner.check_overrides({9: {"days": [1]}}, {1})


class ApplyOverrideTest(unittest.TestCase):
    def test_pinned_days_set_count_and_mark_custom(self):
        base = usage(1, start=2, target=2)
        item = planner.apply_override(base, planner.check_overrides({1: {"days": [0, 3, 5]}}, {1})[1])
        self.assertEqual((item["start"], item["target"], item["pinnedDays"], item["custom"]), (3, 3, [0, 3, 5], True))

    def test_over_the_recommended_cap_only_warns(self):
        item = planner.apply_override(usage(1, start=2, target=3), planner.check_overrides({1: {"days": [0, 1, 2, 3, 4]}}, {1})[1])
        self.assertEqual(item["start"], 5)
        self.assertTrue(any("권장 상한" in w for w in item["choiceWarnings"]))

    def test_no_choice_keeps_the_recommendation(self):
        item = usage(1, start=2, target=3)
        self.assertEqual((item["pinnedDays"], item["custom"], item["start"]), (None, False, 2))


class ArrangeWeekTest(unittest.TestCase):
    def arrange(self, items, rules=None, recovery=0):
        return planner.arrange_week(items, rules or {}, recovery)

    def pinned(self, pid, days, **kw):
        item = usage(pid, **kw)
        item = planner.apply_override(item, planner.check_overrides({pid: {"days": days}}, {pid})[pid])
        return item

    def test_pinned_product_is_on_exactly_those_days_and_slots(self):
        item = self.pinned(1, [1, 4], slots=("PM",))
        grid, warnings = self.arrange([item])
        placed = sorted(day for (day, slot), items in grid.items() if item in items)
        self.assertEqual(placed, [1, 4])
        self.assertEqual({slot for (day, slot), items in grid.items() if item in items}, {"PM"})
        self.assertEqual(item["days"], [1, 4])
        self.assertEqual(warnings, [])

    def test_others_are_arranged_around_pinned_ones_to_avoid_clashes(self):
        a = self.pinned(1, [0, 2, 4], slots=("PM",))
        b = usage(2, slots=("PM",), start=3, target=3)
        grid, warnings = self.arrange([b, a], rules={(1, 2): "avoid", (2, 1): "avoid"})
        self.assertEqual(a["days"], [0, 2, 4])                    # 고정한 요일은 그대로
        self.assertFalse(set(b["days"]) & {0, 2, 4})               # avoid인 제품은 다른 날
        self.assertEqual(warnings, [])

    def test_unavoidable_clash_is_kept_but_warned(self):
        a = self.pinned(1, [0, 1, 2], slots=("PM",))
        b = self.pinned(2, [0, 1, 2], slots=("PM",))
        grid, warnings = self.arrange([a, b], rules={(1, 2): "avoid", (2, 1): "avoid"})
        self.assertEqual((a["days"], b["days"]), ([0, 1, 2], [0, 1, 2]))   # 따르되
        self.assertTrue(any("정한 요일을 바꿔" in w for w in warnings))     # 경고한다

    def test_unpinned_behaviour_is_unchanged(self):
        item = usage(1, slots=("PM",), start=3, target=3)
        grid, _ = self.arrange([item])
        self.assertEqual(len(item["days"]), 3)
        self.assertEqual(item["days"], planner.spread(3, 0))

    def test_public_usage_tells_whether_days_were_pinned(self):
        item = self.pinned(1, [2], slots=("PM",))
        self.arrange([item])
        self.assertTrue(planner.public_usage(item)["pinnedDays"])
        free = usage(2, slots=("PM",), start=2, target=2)
        self.arrange([free])
        self.assertFalse(planner.public_usage(free)["pinnedDays"])


if __name__ == "__main__":
    unittest.main()
