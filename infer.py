"""성분표가 없는 제품의 성분을 제품명에서 추정한다.

성분표가 아직 들어오지 않은 제품도 루틴·겹침·추천이 돌도록, 제품명에 적힌 성분 이름만 보고 성분을 정한다.
예: "레티날 300ppm 크림" → 레티날 0.03%, "아하/바하 클래리파잉 토너" → AHA, BHA.
추정한 성분에는 inferred를 붙인다. 화면은 이것을 "추정"으로 보인다. 제품명에 없는 성분은 알 수 없다.
성분표가 있는 제품은 추정하지 않는다(db.products가 성분이 하나도 없을 때만 부른다).
"""

import re

# (찾을 말, 화면에 쓸 이름, 계열과 효과를 빌려 올 사전 성분). 찾을 말은 정규식이고, 띄어쓰기를 없앤 소문자 제품명에서 찾는다.
# 영문 약어(aha, bha, lha, pha, b3, b5)는 다른 낱말의 일부(alpha 등)에 걸리지 않게 앞뒤가 영문·숫자가 아닐 때만 찾는다.
RULES = [
    (r"레티날", "레티날", "레티놀"),
    (r"레티놀", "레티놀", "레티놀"),
    (r"(?<![a-z])aha(?![a-z])|아하|글리콜", "AHA", "글리콜산"),
    (r"락틱", "락틱애씨드", "락틱애씨드"),
    (r"(?<![a-z])bha(?![a-z])|바하|살리실", "BHA", "살리실산"),
    (r"(?<![a-z])lha(?![a-z])", "LHA", "살리실산"),
    (r"(?<![a-z])pha(?![a-z])|파하|글루코노락톤", "PHA", "글루코노락톤"),
    (r"벤조일", "벤조일퍼옥사이드", "벤조일퍼옥사이드"),
    (r"나이아신|(?<![a-z0-9])b3(?![0-9])", "나이아신아마이드", "나이아신아마이드"),
    (r"비타민c|비타c|아스코빅", "비타민C", "아스코빅애씨드"),
    (r"시카|병풀|마데카|센텔라", "병풀(시카)", "병풀추출물"),
    (r"판테놀|판토텐산|(?<![a-z0-9])b5(?![0-9])", "판테놀", "판테놀"),
    (r"히알루론|히아루론|히알루로닉", "히알루론산", "히알루론산"),
    (r"세라마이드", "세라마이드", "세라마이드엔피"),
    (r"펩타이드|펩타", "펩타이드", "팔미토일트라이펩타이드-1"),
]
AMOUNT = re.compile(r"(\d+(?:\.\d+)?)(%|ppm)")
NEAR = 5   # 성분 이름과 함량 사이에 이 글자 수까지 떨어져 있어도 그 성분의 함량으로 본다


def infer(name, dictionary):
    """제품명에서 추정한 성분 목록(제품명에 나온 순서).

    dictionary: 사전 성분 이름 → {"family", "active", "effects"}. 추정한 성분은 그 사전 성분의 계열과 효과를 빌린다.
    """
    text = re.sub(r"\s+", "", str(name or "").lower())
    amounts = [(m.start(), m.end(), float(m.group(1)) / (10000 if m.group(2) == "ppm" else 1))
               for m in AMOUNT.finditer(text)]
    used, found = set(), []
    for pattern, label, base in RULES:
        match = re.search(pattern, text)
        if not match or base not in dictionary:
            continue
        # 함량은 성분 이름 바로 뒤의 것을 먼저, 없으면 바로 앞의 것을 쓴다. 한 함량은 한 성분에만 붙인다.
        after = [a for a in amounts if a not in used and 0 <= a[0] - match.end() <= NEAR]
        before = [a for a in amounts if a not in used and 0 <= match.start() - a[1] <= NEAR]
        amount = (after[:1] or before[-1:] or [None])[0]
        if amount:
            used.add(amount)
        info = dictionary[base]
        found.append((match.start(), {
            "name": label, "inci": "", "family": info["family"], "active": info["active"],
            "percent": round(amount[2], 4) if amount else None, "effects": list(info["effects"]),
            "base": base, "inferred": True}))
    return [ingredient for _, ingredient in sorted(found, key=lambda item: item[0])]
