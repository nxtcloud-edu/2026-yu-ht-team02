"""제품명에서 성분을 추정하는 규칙을 확인한다. DB 없이 seed.py의 성분 사전으로 돈다."""

import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))

import infer  # noqa: E402
import seed  # noqa: E402

ACTIVE = {name: bool(active) for name, active, *_ in seed.FAMILIES}
DICTIONARY = {name: {"family": family, "active": ACTIVE[family], "effects": effects}
              for name, _, family, effects in seed.INGREDIENTS}


def guess(name):
    return [(i["name"], i["percent"], i["family"]) for i in infer.infer(name, DICTIONARY)]


class InferTest(unittest.TestCase):
    def test_actives_and_strength_from_name(self):
        self.assertEqual(guess("레티날 300ppm 크림"), [("레티날", 0.03, "레티노이드")])
        self.assertEqual(guess("나이아신아마이드 20% 세럼"), [("나이아신아마이드", 20.0, "나이아신아마이드")])
        self.assertEqual(guess("8% 아하 젤 각질제거제"), [("AHA", 8.0, "AHA")])
        self.assertEqual(guess("NMN 1% 나이아신아마이드 2% 에너자이징 글로우 세럼"), [("나이아신아마이드", 2.0, "나이아신아마이드")])

    def test_several_ingredients_in_name_order(self):
        self.assertEqual(guess("아하/바하 클래리파잉 토너"), [("AHA", None, "AHA"), ("BHA", None, "BHA")])
        self.assertEqual(guess("비건 아하파하 앰플"), [("AHA", None, "AHA"), ("PHA", None, "PHA")])
        self.assertEqual(guess("레티놀 시카 흔적 장벽 크림"), [("레티놀", None, "레티노이드"), ("병풀(시카)", None, "기본")])

    def test_short_codes_do_not_match_inside_other_words(self):
        self.assertEqual(guess("프로 B5 크림"), [("판테놀", None, "기본")])
        self.assertEqual(guess("비타 B3 크림"), [("나이아신아마이드", None, "나이아신아마이드")])
        self.assertEqual(guess("알파 Alpha 크림"), [])
        self.assertEqual(guess("녹두 약산성 클렌징폼"), [])

    def test_guess_borrows_family_effects_and_is_marked(self):
        retinal = infer.infer("레티날 300ppm 크림", DICTIONARY)[0]
        self.assertTrue(retinal["inferred"])
        self.assertTrue(retinal["active"])
        self.assertEqual(retinal["base"], "레티놀")
        self.assertIn("주름개선", retinal["effects"])


if __name__ == "__main__":
    unittest.main()
