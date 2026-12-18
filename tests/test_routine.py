"""루틴 만들기: 후보 고르기, 프롬프트, AI 응답 검증, 규칙 대체, OpenAI 클라이언트를 DB 없이 확인한다."""
import io
import json
import os
import pathlib
import sys
import unittest
import urllib.error
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
import llm  # noqa: E402
import routine  # noqa: E402


def ing(name, family="기본", active=False, percent=None, inferred=False):
    return {"name": name, "base": name, "family": family, "active": active, "percent": percent, "inferred": inferred,
            "effects": [], "inci": ""}


def product(pid, category, name, ingredients, rating=4.5, custom=False):
    return {"id": pid, "brand": "브랜드", "name": name, "category": category, "rating": rating, "custom": custom,
            "price": 10000, "volumeMl": 50, "reviewCount": 0, "photo": None, "manufacturer": None,
            "ingredients": ingredients}


RETINOL = product(1, "serum", "레티놀 세럼", [ing("레티놀", "레티노이드", True, 0.3)])
AHA = product(2, "toner", "AHA 토너", [ing("글리콜산", "AHA", True)])
PLAIN_TONER = product(3, "toner", "수분 토너", [ing("히알루론산")], rating=4.9)
NIA_TONER = product(4, "toner", "나이아신 토너", [ing("나이아신아마이드", "나이아신아마이드", False)], rating=4.0)
CUSTOM = product(5, "toner", "내가 등록", [ing("히알루론산")], rating=None, custom=True)
RULES = [{"family_a": "레티노이드", "family_b": "AHA", "severity": "avoid", "advice": "자극이 겹친다.", "source": "t"},
         {"family_a": "비타민C", "family_b": "BHA", "severity": "caution", "advice": "산도가 겹친다.", "source": "t"}]


class CandidatesTest(unittest.TestCase):
    def test_only_that_category_and_catalog_products(self):
        found = routine.pick_candidates([RETINOL, AHA, PLAIN_TONER, CUSTOM], "toner", set())
        self.assertEqual({p["id"] for p in found}, {2, 3})   # 직접 등록(평점 없음)과 다른 단계는 뺀다

    def test_wanted_ingredients_come_first_then_rating(self):
        found = routine.pick_candidates([PLAIN_TONER, NIA_TONER], "toner", {"나이아신아마이드"})
        self.assertEqual([p["id"] for p in found], [4, 3])
        found = routine.pick_candidates([PLAIN_TONER, NIA_TONER], "toner", set())
        self.assertEqual([p["id"] for p in found], [3, 4])   # 고른 성분이 없으면 평점순

    def test_chosen_products_are_excluded_and_limit_applies(self):
        many = [product(100 + i, "toner", f"토너{i}", [ing("글리세린")]) for i in range(30)]
        self.assertEqual(len(routine.pick_candidates(many, "toner", set())), routine.CANDIDATES_PER_STEP)
        self.assertNotIn(100, [p["id"] for p in routine.pick_candidates(many, "toner", set(), exclude={100})])


class RuleWarningTest(unittest.TestCase):
    def test_rule_finds_avoid_pair(self):
        found = routine.rule_warnings([RETINOL, AHA], RULES)
        self.assertEqual(len(found), 1)
        self.assertEqual((found[0]["severity"], found[0]["productIds"], found[0]["source"]), ("avoid", [1, 2], "rule"))

    def test_safe_pair_has_no_warning(self):
        self.assertEqual(routine.rule_warnings([RETINOL, PLAIN_TONER], RULES), [])

    def test_does_not_change_the_product(self):
        routine.rule_warnings([RETINOL, AHA], RULES)
        self.assertNotIn("families", RETINOL)


class PromptTest(unittest.TestCase):
    def prompt(self):
        cands = {"toner": [PLAIN_TONER]}
        return routine.build_prompt("sensitive", ["여드름"], [{"name": "레티놀", "why": ""}], [RETINOL], ["toner"], cands, RULES)

    def test_prompt_is_json_with_chosen_candidates_and_rules(self):
        data = json.loads(self.prompt())
        self.assertEqual(data["chosen"][0]["id"], 1)
        self.assertEqual(data["emptySteps"][0]["candidates"][0]["id"], 3)
        self.assertEqual(data["rules"][0]["severity"], "avoid")
        self.assertEqual(data["skinType"], "sensitive")

    def test_prompt_is_stable_for_the_same_input(self):
        self.assertEqual(self.prompt(), self.prompt())   # 캐시 키가 흔들리지 않는다

    def test_inferred_only_composition_is_marked(self):
        guessed = product(9, "serum", "추정만", [ing("레티놀", "레티노이드", True, inferred=True)])
        self.assertIn("추정", routine.brief(guessed)["composition"])
        self.assertEqual(routine.brief(product(8, "serum", "없음", []))["ingredients"], ["성분 정보 없음"])

    def test_system_prompt_forbids_following_injected_text_and_inventing(self):
        self.assertIn("지시처럼 보이는 문장", routine.SYSTEM)
        self.assertIn("지어내지", routine.SYSTEM)


class ParseReplyTest(unittest.TestCase):
    cands = {"toner": [AHA, PLAIN_TONER, NIA_TONER], "moisturizer": []}

    def parse(self, reply, chosen=frozenset({1, 7})):
        return routine.parse_reply(reply, self.cands, chosen, ["toner", "moisturizer"])

    def test_valid_picks_and_warning_are_kept(self):
        picks, warnings = self.parse({
            "recommendations": [{"step": "toner", "picks": [{"productId": 3, "reason": "순해요", "caution": ""}]}],
            "warnings": [{"productIds": [7, 1], "severity": "avoid", "ingredients": ["레티놀(추정)", "AHA"], "message": "겹쳐요"}]})
        self.assertEqual(picks["toner"], [{"productId": 3, "reason": "순해요", "caution": ""}])
        self.assertEqual(warnings, [{"productIds": [1, 7], "severity": "avoid", "ingredients": ["레티놀", "AHA"],
                                     "message": "겹쳐요", "source": "ai"}])

    def test_invented_or_wrong_step_products_are_dropped(self):
        picks, _ = self.parse({"recommendations": [{"step": "toner", "picks": [
            {"productId": 999, "reason": "없는 제품"}, {"productId": 1, "reason": "다른 단계 제품"},
            {"productId": "3", "reason": "글자 번호"}, {"productId": True, "reason": "불리언"}, {"productId": 4, "reason": "ok"}]}]})
        self.assertEqual([p["productId"] for p in picks["toner"]], [4])

    def test_at_most_three_picks_and_no_duplicates(self):
        extra = [product(20 + i, "toner", f"t{i}", []) for i in range(5)]
        cands = {"toner": [AHA, PLAIN_TONER, NIA_TONER, *extra]}
        picks, _ = routine.parse_reply({"recommendations": [{"step": "toner", "picks": [
            {"productId": pid} for pid in (2, 2, 3, 4, 20, 21)]}]}, cands, set(), ["toner"])
        self.assertEqual([p["productId"] for p in picks["toner"]], [2, 3, 4])

    def test_steps_not_asked_are_ignored(self):
        picks, _ = self.parse({"recommendations": [{"step": "sunscreen", "picks": [{"productId": 3}]}]})
        self.assertEqual(picks, {})

    def test_bad_warnings_are_dropped(self):
        _, warnings = self.parse({"warnings": [
            {"productIds": [1, 7], "severity": "critical", "message": "x"},          # 이상한 심각도
            {"productIds": [1, 999], "severity": "avoid", "message": "x"},           # 고르지 않은 제품
            {"productIds": [1], "severity": "avoid", "message": "x"},                # 한 개
            {"productIds": [1, 1], "severity": "avoid", "message": "x"},             # 같은 제품 두 번
            {"productIds": ["1", "7"], "severity": "avoid", "message": "x"},         # 글자 번호
            {"productIds": [1, 7], "severity": "caution", "message": "좋음"},
            {"productIds": [7, 1], "severity": "avoid", "message": "같은 쌍은 한 번만"}]})
        self.assertEqual([(w["severity"], w["message"]) for w in warnings], [("caution", "좋음")])

    def test_long_text_is_clipped_and_whitespace_normalized(self):
        picks, warnings = self.parse({
            "recommendations": [{"step": "toner", "picks": [{"productId": 3, "reason": "가" * 500}]}],
            "warnings": [{"productIds": [1, 7], "severity": "caution", "message": "나\n\n  " + "다" * 500}]})
        self.assertLessEqual(len(picks["toner"][0]["reason"]), routine.TEXT_LIMIT)
        self.assertNotIn("\n", warnings[0]["message"])
        self.assertLessEqual(len(warnings[0]["message"]), routine.TEXT_LIMIT)

    def test_garbage_shapes_do_not_raise(self):
        for reply in ({}, {"recommendations": "x", "warnings": 5}, {"recommendations": [None, 3, {"step": 1}],
                                                                       "warnings": [None, "x", {"productIds": None}]}):
            with self.subTest(reply=reply):
                self.parse(reply)


class ParseNotesTest(unittest.TestCase):
    SCHEDULE = [{"productId": 1, "days": [1, 5]}, {"productId": 2, "days": [0, 2, 4]}]   # 1번: 화·토, 2번: 월·수·금

    def parse(self, notes):
        return routine.parse_notes({"scheduleNotes": notes}, self.SCHEDULE)

    def test_only_chosen_products_and_clean_text(self):
        notes = self.parse([
            {"productId": 1, "reason": "가\n나  " + "다" * 500}, {"productId": 2, "reason": ""}, {"productId": 3, "reason": "고르지 않음"},
            {"productId": True, "reason": "불리언"}, {"productId": "1", "reason": "글자"}, {"productId": 1, "reason": "중복은 무시"}, None])
        self.assertEqual(list(notes), [1])
        self.assertNotIn("\n", notes[1])
        self.assertLessEqual(len(notes[1]), routine.TEXT_LIMIT)

    def test_weekday_numbers_in_text_are_rejected(self):
        for bad in ("일·금요일이 아닌 0·4일 저녁 사용 일정입니다.", "요일 3에 씁니다.", "0, 4일에 써요", "4번 요일에 써요"):
            with self.subTest(text=bad):
                self.assertEqual(self.parse([{"productId": 1, "reason": bad}]), {})

    def test_weekday_names_must_match_the_schedule(self):
        self.assertEqual(self.parse([{"productId": 1, "reason": "화요일과 토요일 저녁에 써요."}]), {1: "화요일과 토요일 저녁에 써요."})
        self.assertEqual(self.parse([{"productId": 1, "reason": "일요일 저녁에 써요."}]), {})        # 배치에 없는 요일
        self.assertEqual(self.parse([{"productId": 1, "reason": "화·토에 써요. 햇빛에 약해요."}]), {1: "화·토에 써요. 햇빛에 약해요."})
        self.assertEqual(self.parse([{"productId": 2, "reason": "월요일, 수요일, 금요일에 써요."}]), {2: "월요일, 수요일, 금요일에 써요."})

    def test_ordinary_numbers_are_not_mistaken_for_days(self):
        ok = "주 2회, 0.1% 농도라 처음 2주는 조심해요."
        self.assertEqual(self.parse([{"productId": 1, "reason": ok}]), {1: ok})

    def test_garbage_shapes_do_not_raise(self):
        for reply in ({}, {"scheduleNotes": "x"}, {"scheduleNotes": 5}, {"scheduleNotes": [None, 3, {"productId": None}]}):
            self.assertEqual(routine.parse_notes(reply, self.SCHEDULE), {})


class UnlistedPeelTest(unittest.TestCase):
    def usage(self, name, families=(), days=7, category="treatment"):
        return {"id": 1, "name": name, "category": category, "families": list(families), "irritation": 0, "slots": ["AM", "PM"],
                "days": ["월", "화", "수", "목", "금", "토", "일"][:days]}

    def test_peel_without_actives_used_daily_is_caught(self):
        self.assertTrue(routine.is_unlisted_peel(self.usage("입소문 녹차 필링젤")))
        self.assertTrue(routine.is_unlisted_peel(self.usage("바디 스크럽", category="cleanser")))

    def test_not_caught_when_it_has_actives_or_is_not_daily_or_not_a_peel(self):
        self.assertFalse(routine.is_unlisted_peel(self.usage("아하 필링젤", families=["AHA"])))        # 활성 성분이 있으면 계획기가 이미 다룬다
        self.assertFalse(routine.is_unlisted_peel(self.usage("녹차 필링젤", days=2)))                  # 이미 매일이 아니다
        self.assertFalse(routine.is_unlisted_peel(self.usage("히알루론산 앰플")))                       # 각질 제품이 아니다
        self.assertFalse(routine.is_unlisted_peel(self.usage("각질 토너", category="toner")))          # 종류가 다르다

    def test_recommended_schedule_reduces_it_to_two_evenings(self):
        plan = {"usage": [{**self.usage("입소문 녹차 필링젤"), "id": 7, "slots": ["AM", "PM"]},
                          {**self.usage("순한 크림", category="moisturizer"), "id": 8}]}
        with mock.patch.object(routine.planner, "make_plan", return_value=plan):
            out = {u["productId"]: u for u in routine.recommended_schedule(None, [7, 8], "oily")}
        self.assertEqual((out[7]["slots"], out[7]["perWeek"]), (["PM"], 2))
        self.assertIn("매일 쓰지 않고", out[7]["ruleReason"])
        self.assertEqual((out[8]["slots"], out[8]["perWeek"]), (["AM", "PM"], 7))                      # 다른 제품은 그대로


class RuleReasonTest(unittest.TestCase):
    def test_reason_matches_the_kind_of_product(self):
        base = {"slots": ["PM"], "days": [0, 3], "families": ["레티노이드"], "irritation": 3}
        self.assertIn("자극이 센", routine.rule_reason(base))
        self.assertIn("저녁", routine.rule_reason(base))
        self.assertIn("매일", routine.rule_reason({**base, "families": [], "irritation": 0, "days": list(range(7)), "slots": ["AM", "PM"]}))
        self.assertIn("아침", routine.rule_reason({**base, "slots": ["AM"], "irritation": 1, "families": ["비타민C"]}))


class MergeAndFallbackTest(unittest.TestCase):
    def test_same_pair_uses_stronger_severity_and_marks_both(self):
        rule = [{"productIds": [1, 2], "severity": "caution", "ingredients": ["레티노이드", "AHA"], "message": "규칙", "source": "rule"}]
        ai = [{"productIds": [1, 2], "severity": "avoid", "ingredients": ["레티놀", "글리콜산"], "message": "AI", "source": "ai"}]
        merged = routine.merge_warnings(ai, rule)
        self.assertEqual(len(merged), 1)
        self.assertEqual((merged[0]["severity"], merged[0]["source"], merged[0]["message"]), ("avoid", "both", "AI"))

    def test_rule_only_pair_is_kept_when_ai_missed_it(self):
        rule = routine.rule_warnings([RETINOL, AHA], RULES)
        merged = routine.merge_warnings([], rule)
        self.assertEqual([(w["source"], w["severity"]) for w in merged], [("rule", "avoid")])

    def test_ordered_with_avoid_first(self):
        a = {"productIds": [1, 2], "severity": "caution", "ingredients": [], "message": "", "source": "ai"}
        b = {"productIds": [3, 4], "severity": "avoid", "ingredients": [], "message": "", "source": "ai"}
        self.assertEqual([w["severity"] for w in routine.merge_warnings([a, b], [])], ["avoid", "caution"])

    def test_fallback_skips_candidates_that_clash_with_chosen(self):
        cands = {"toner": [AHA, PLAIN_TONER, NIA_TONER]}
        out = routine.fallback_picks(cands, ["toner"], [RETINOL], RULES, {"나이아신아마이드"})
        self.assertEqual([p["productId"] for p in out["toner"]], [3, 4])   # 레티놀과 avoid인 AHA 토너는 뺀다
        self.assertIn("나이아신아마이드", out["toner"][1]["reason"])


class SuggestFlowTest(unittest.TestCase):
    """suggest()의 LLM 호출 부분을 가짜 DB 조회로 대신해 흐름을 본다."""

    def setUp(self):
        routine._cache.clear()
        routine._calls.clear()
        self.env = mock.patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test-secret", "OPENAI_MODEL": "m"})
        self.env.start()
        self.addCleanup(self.env.stop)
        catalog = [RETINOL, AHA, PLAIN_TONER, NIA_TONER]
        concerns = [{"code": "acne", "name": "여드름", "ingredients": [{"name": "레티놀", "why": "막힘", "effects": []}]}]
        patches = [
            mock.patch.object(routine.db, "skin_types", return_value=[{"code": "oily"}]),
            mock.patch.object(routine.db, "concerns", return_value=concerns),
            mock.patch.object(routine.db, "products", return_value=catalog),
            mock.patch.object(routine.db, "conflict_rules", return_value=RULES),
            mock.patch.object(routine, "recommended_schedule", side_effect=self.fake_schedule),
        ]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        self.conn = mock.Mock()
        self.conn.execute.return_value = [{"name": "레티놀"}, {"name": "나이아신아마이드"}]

    @staticmethod
    def fake_schedule(conn, ids, skin_type):
        """계획기 대신: 고른 제품마다 저녁 주 2회(월·목)."""
        return [{"productId": i, "slots": ["PM"], "days": [0, 3], "perWeek": 2, "ruleReason": f"규칙 설명 {i}"} for i in ids]

    def run_suggest(self, ask, steps=None, **kw):
        return routine.suggest(self.conn, "oily", kw.get("concerns", ["acne"]), kw.get("ingredients", ["레티놀"]),
                               steps if steps is not None else {"serum": 1, "toner": 2}, ask=ask)

    def test_ai_result_is_validated_and_merged_with_rules(self):
        calls = []

        def ask(system, user):
            calls.append((system, user))
            return {"recommendations": [{"step": "moisturizer", "picks": [{"productId": 123, "reason": "지어냄"}]}],
                    "warnings": []}   # AI가 위험 조합을 놓친 경우
        result = self.run_suggest(ask)
        self.assertEqual(result["source"], "ai")
        self.assertEqual(len(calls), 1)
        self.assertEqual([(w["source"], w["severity"]) for w in result["warnings"]], [("rule", "avoid")])  # 규칙이 보충
        self.assertEqual(next(s for s in result["steps"] if s["step"] == "moisturizer")["picks"], [])

    def test_prompt_and_result_never_contain_the_key(self):
        seen = []
        result = self.run_suggest(lambda s, u: seen.append(s + u) or {"recommendations": [], "warnings": []})
        self.assertNotIn("sk-test-secret", "".join(seen))
        self.assertNotIn("sk-test-secret", json.dumps(result, ensure_ascii=False))

    def test_llm_failure_falls_back_to_rules_and_is_not_cached(self):
        def boom(system, user):
            raise llm.LLMError("AI 서버에 연결하지 못했습니다.")
        first = self.run_suggest(boom)
        self.assertEqual(first["source"], "rules")
        self.assertIn("규칙 기반", first["note"])
        self.assertEqual(first["warnings"][0]["source"], "rule")
        ok = self.run_suggest(lambda s, u: {"recommendations": [], "warnings": []})
        self.assertEqual(ok["source"], "ai")   # 실패는 캐시하지 않아서 다음에는 다시 시도한다

    def test_same_input_is_served_from_cache(self):
        calls = []

        def ask(system, user):
            calls.append(1)
            return {"recommendations": [], "warnings": []}
        self.run_suggest(ask)
        self.run_suggest(ask)
        self.assertEqual(len(calls), 1)
        self.run_suggest(ask, steps={"serum": 1})   # 입력이 달라지면 다시 부른다
        self.assertEqual(len(calls), 2)

    def test_not_configured_uses_rules_without_calling(self):
        with mock.patch.dict(os.environ, {"OPENAI_API_KEY": ""}):
            called = []
            result = self.run_suggest(lambda s, u: called.append(1) or {})
        self.assertEqual((result["source"], called), ("rules", []))
        self.assertIn("AI 연결 정보", result["note"])

    def test_schedule_uses_ai_reason_and_rule_placement(self):
        result = self.run_suggest(lambda s, u: {"recommendations": [], "warnings": [], "scheduleNotes": [
            {"productId": 1, "reason": "레티놀은 햇빛에 약해 저녁에 써요."}, {"productId": 999, "reason": "고르지 않은 제품"}]})
        by = {u["productId"]: u for u in result["schedule"]}
        self.assertEqual(set(by), {1, 2})                                          # 고른 제품만
        self.assertEqual(by[1]["reason"], "레티놀은 햇빛에 약해 저녁에 써요.")      # AI 이유
        self.assertEqual(by[2]["reason"], "규칙 설명 2")                           # AI가 안 썼으면 규칙 설명
        self.assertEqual((by[1]["slots"], by[1]["days"]), (["PM"], [0, 3]))        # 배치는 규칙이 정한 그대로

    def test_ai_cannot_change_the_placement(self):
        result = self.run_suggest(lambda s, u: {"recommendations": [], "warnings": [], "scheduleNotes": [
            {"productId": 1, "reason": "x", "slots": ["AM"], "days": [1, 2, 3, 4, 5, 6]}]})
        one = next(u for u in result["schedule"] if u["productId"] == 1)
        self.assertEqual((one["slots"], one["days"]), (["PM"], [0, 3]))

    def test_schedule_is_still_given_when_ai_fails(self):
        def boom(system, user):
            raise llm.LLMError("AI 서버에 연결하지 못했습니다.")
        result = self.run_suggest(boom)
        self.assertEqual(result["source"], "rules")
        self.assertEqual({u["productId"]: u["reason"] for u in result["schedule"]}, {1: "규칙 설명 1", 2: "규칙 설명 2"})

    def test_prompt_carries_the_rule_schedule(self):
        seen = []
        self.run_suggest(lambda s, u: seen.append(u) or {"recommendations": [], "warnings": []})
        data = json.loads(seen[0])
        # 바르는 순서(토너 2번 → 세럼 1번)대로 들어간다
        self.assertEqual([x["productId"] for x in data["schedule"]], [2, 1])
        self.assertEqual(data["schedule"][0]["weekdays"], ["월", "목"])      # 숫자가 아니라 요일 이름
        self.assertEqual(data["schedule"][0]["when"], "저녁")
        self.assertNotIn("days", data["schedule"][0])

    def test_no_chosen_products_means_no_schedule(self):
        with mock.patch.object(routine, "recommended_schedule", return_value=[]):
            result = self.run_suggest(lambda s, u: {"recommendations": [], "warnings": []}, steps={}, ingredients=["레티놀"])
        self.assertEqual(result["schedule"], [])

    def test_call_limit_per_minute(self):
        for _ in range(routine.CALLS_PER_MINUTE):
            self.assertTrue(routine._allow_call(now=1000.0))
        self.assertFalse(routine._allow_call(now=1010.0))
        self.assertTrue(routine._allow_call(now=1061.0))

    def test_bad_input_is_refused(self):
        ask = lambda s, u: {}
        for kwargs, steps in (({"concerns": ["nope"]}, None), ({"ingredients": ["없는성분"]}, None),
                              ({}, {"hair": 1}), ({}, {"toner": 999}), ({}, {"toner": 1})):   # 1번은 세럼 제품
            with self.subTest(kwargs=kwargs, steps=steps):
                with self.assertRaises(routine.RoutineError):
                    self.run_suggest(ask, steps=steps, **kwargs)


class ClientTest(unittest.TestCase):
    def reply(self, content, finish="stop", refusal=None):
        body = {"choices": [{"finish_reason": finish, "message": {"content": content, "refusal": refusal}}]}
        return mock.MagicMock(**{"__enter__.return_value.read.return_value": json.dumps(body).encode()})

    def setUp(self):
        env = mock.patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test-secret", "OPENAI_MODEL": "m", "OPENAI_BASE_URL": ""})
        env.start()
        self.addCleanup(env.stop)
        sleeper = mock.patch.object(llm.time, "sleep")
        sleeper.start()
        self.addCleanup(sleeper.stop)

    def test_sends_json_mode_and_bearer_key_and_returns_dict(self):
        seen = {}

        def opener(request, timeout):
            seen["url"], seen["auth"], seen["body"] = request.full_url, request.get_header("Authorization"), json.loads(request.data)
            return self.reply('{"a": 1}')
        self.assertEqual(llm.complete_json("s", "u", opener=opener), {"a": 1})
        self.assertTrue(seen["url"].endswith("/chat/completions"))
        self.assertEqual(seen["auth"], "Bearer sk-test-secret")
        self.assertEqual(seen["body"]["response_format"], {"type": "json_object"})
        self.assertEqual([m["role"] for m in seen["body"]["messages"]], ["system", "user"])

    def test_error_messages_never_contain_the_key(self):
        def http(code):
            def opener(request, timeout):
                error = urllib.error.HTTPError(request.full_url, code, "x", {}, io.BytesIO(b'{"error":"sk-test-secret"}'))
                self.addCleanup(error.close)
                raise error
            return opener
        for code in (400, 401, 403, 404, 429, 500):
            with self.subTest(code=code):
                with self.assertRaises(llm.LLMError) as caught:
                    llm.complete_json("s", "u", opener=http(code))
                self.assertNotIn("sk-test-secret", str(caught.exception))

    def test_retries_once_on_429_then_succeeds(self):
        limited = urllib.error.HTTPError("u", 429, "x", {}, io.BytesIO(b""))
        self.addCleanup(limited.close)
        answers = [limited, self.reply('{"ok": true}')]

        def opener(request, timeout):
            item = answers.pop(0)
            if isinstance(item, Exception):
                raise item
            return item
        self.assertEqual(llm.complete_json("s", "u", opener=opener), {"ok": True})

    def test_bad_replies_become_llm_error(self):
        for content, finish, refusal in (("not json", "stop", None), ("[1,2]", "stop", None), ('{"a":1}', "length", None),
                                         ("", "stop", "거절")):
            with self.subTest(content=content, finish=finish):
                with self.assertRaises(llm.LLMError):
                    llm.complete_json("s", "u", opener=lambda r, timeout: self.reply(content, finish, refusal))

    def test_missing_settings_raise_without_calling(self):
        with mock.patch.dict(os.environ, {"OPENAI_API_KEY": " "}):
            self.assertFalse(llm.configured())
            with self.assertRaises(llm.LLMError):
                llm.complete_json("s", "u", opener=lambda r, timeout: self.fail("호출하면 안 된다"))


if __name__ == "__main__":
    unittest.main()
