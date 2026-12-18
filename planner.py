"""고른 제품과 피부 타입으로 겹침을 검사하고 한 주의 아침·저녁 루틴을 만든다.

판단은 모두 DB의 규칙(성분 계열, 겹침 규칙, 피부 타입별 상한과 회복 밤 수)으로 한다. AI를 부르지 않는다.

순서:
1. 제품마다 활성 성분 계열과 자극 단계를 모은다. 기본 계열은 뺀다.
2. 겹침을 찾는다: 같은 계열이 여러 제품에 있는 중복, 겹침 규칙에 걸리는 제품 쌍.
3. 제품마다 쓰는 때(아침, 저녁)와 첫 주 횟수, 적응한 뒤 목표 횟수를 정한다.
4. 요일에 배치한다. avoid 쌍은 같은 날, caution 쌍과 자극 성분이 겹치는 중복은 같은 때에 두지 않는다.
   자극이 센 성분을 쓸 때는 피부 타입이 정한 회복 밤 수만큼 그 성분이 없는 밤을 남긴다.
   피할 수 없으면 배치하고 경고를 남긴다.
5. 회복 밤을 고른다. 센 성분을 쓴 밤 바로 다음 밤을 먼저 고른다.
"""

import db

DAYS = ["월", "화", "수", "목", "금", "토", "일"]
SLOTS = ["AM", "PM"]
CATEGORY_ORDER = list(db.CATEGORIES)   # 같은 때 안에서 바르는 순서
# 한 때에 하나만 쓰는 종류. 같은 종류의 활성 제품을 쓰는 때에는 기본 제품을 쉰다.
ONE_PER_SLOT = {"cleanser", "toner", "moisturizer", "sunscreen"}
STRONG = 2                             # 이 자극 단계 이상이면 저녁에 쓰고 회복 밤을 따로 둔다
RECOVERY_EFFECTS = {"장벽강화", "진정"}
RECOVERY_ADVICE = "이 밤에는 각질·여드름·레티놀 성분을 쉬고 세안, 보습, 장벽 제품만 씁니다."
DISCLAIMER = "의료 조언이 아닙니다. 목업 규칙으로 만든 계획이며, 자극이 있으면 사용을 멈추고 전문가와 상의하세요."


class PlanError(Exception):
    """입력이 틀렸을 때 낸다."""


def check_overrides(overrides, ids):
    """사용자가 정한 때, 요일, 횟수를 확인한다.
    {제품 번호: {"slots": ["AM", "PM"] 중 일부, "days": [0~6 요일 번호(월=0)], "perWeek": 1~7}}.

    칸은 모두 생략할 수 있다. 생략한 칸은 앱의 권장값을 쓴다. days를 정하면 횟수는 그 개수가 된다(perWeek와 다르면 days를 따른다).
    """
    checked = {}
    for product_id, choice in (overrides or {}).items():
        if product_id not in ids:
            raise PlanError(f"고르지 않은 제품의 사용법이 있습니다: {product_id}")
        if not isinstance(choice, dict) or set(choice) - {"slots", "perWeek", "days"}:
            raise PlanError("사용법은 slots, days, perWeek만 적습니다.")
        slots, per_week, days = choice.get("slots"), choice.get("perWeek"), choice.get("days")
        if slots is not None and (not isinstance(slots, list) or not slots or len(set(slots)) != len(slots)
                                  or set(slots) - set(SLOTS)):
            raise PlanError("slots는 AM, PM 가운데 하나 이상입니다.")
        if per_week is not None and (not isinstance(per_week, int) or isinstance(per_week, bool) or not 1 <= per_week <= 7):
            raise PlanError("perWeek는 1~7입니다.")
        if days is not None and (not isinstance(days, list) or not days or len(set(days)) != len(days)
                                 or not all(isinstance(d, int) and not isinstance(d, bool) and 0 <= d <= 6 for d in days)):
            raise PlanError("days는 0(월)~6(일) 사이의 서로 다른 요일 번호입니다.")
        checked[product_id] = {"slots": [s for s in SLOTS if s in slots] if slots else None,
                               "days": sorted(days) if days else None, "perWeek": len(days) if days else per_week}
    return checked


def make_plan(conn, product_ids, skin_type, overrides=None):
    """제품 번호들과 피부 타입 코드로 겹침, 회복 밤, 한 주 아침·저녁 루틴을 돌려준다.

    overrides: 사용자가 내 루틴에서 정한 제품별 때와 횟수(check_overrides 참고). 정한 값이 권장과 다르면 경고만 하고 따른다.
    """
    skin = next((s for s in db.skin_types(conn) if s["code"] == skin_type), None)
    if skin is None:
        raise PlanError(f"피부 타입 '{skin_type}'이 없습니다.")
    ids = sorted(set(product_ids))
    if not ids:
        raise PlanError("제품을 하나 이상 고릅니다.")
    overrides = check_overrides(overrides, set(ids))
    products = db.products(conn, ids)
    missing = sorted(set(ids) - {p["id"] for p in products})
    if missing:
        raise PlanError(f"없는 제품 번호: {missing}")

    families = db.families(conn)
    limits = db.skin_limits(conn, skin_type)
    for product in products:
        product["families"] = sorted({i["family"] for i in product["ingredients"] if i["active"]})
        product["irritation"] = max((families[f]["irritation"] for f in product["families"]), default=0)

    duplicates = find_duplicates(products)
    conflicts = find_conflicts(products, db.conflict_rules(conn))
    rules = pair_rules(conflicts, duplicates, families)
    usage = [apply_override(decide_usage(p, families, limits), overrides.get(p["id"])) for p in products]
    needed = skin["recoveryNights"] if any(u["strong"] for u in usage) else 0
    grid, warnings = arrange_week(usage, rules, needed)
    warnings = data_warnings(products) + [w for u in usage for w in u["choiceWarnings"]] + warnings
    recovery_days = pick_recovery_nights(grid, needed)
    if len(recovery_days) < needed:
        warnings.append(f"회복 밤을 주 {needed}회 남기지 못했습니다(지금 {len(recovery_days)}회). "
                        "자극이 센 제품 수를 줄이세요.")
    return {"skinType": skin_type, "duplicates": duplicates, "conflicts": conflicts,
            "usage": [public_usage(u) for u in usage], "schedule": week_table(grid, recovery_days),
            "recovery": recovery_info(products, recovery_days, needed), "warnings": warnings,
            "disclaimer": DISCLAIMER}


def data_warnings(products):
    """성분 정보가 부족한 제품을 알린다. 모르는 것을 안전하다고 보지 않게 루틴 위에 먼저 띄운다."""
    unknown = [p["name"] for p in products if not p["ingredients"]]
    guessed = [p["name"] for p in products if p["ingredients"] and all(i["inferred"] for i in p["ingredients"])]
    warnings = []
    if unknown:
        warnings.append(f"성분을 알 수 없는 제품 {len(unknown)}개({', '.join(unknown)})는 매일 쓰는 기본 제품으로 두었고 "
                        "겹침 검사에서 빠졌습니다. 각질·여드름·레티놀 성분이 든 제품이면 '직접 등록'으로 전성분을 적어 주세요.")
    if guessed:
        warnings.append(f"성분표가 없는 제품 {len(guessed)}개는 제품명에 적힌 성분만으로 판단했습니다. "
                        "제품명에 없는 성분은 반영하지 못했습니다.")
    return warnings


def find_duplicates(products):
    """같은 활성 계열이 두 제품 이상에 있으면 알린다."""
    owners = {}
    for product in products:
        for family in product["families"]:
            owners.setdefault(family, []).append(product)
    return [{"family": family, "products": [p["name"] for p in found], "productIds": [p["id"] for p in found]}
            for family, found in sorted(owners.items()) if len(found) > 1]


def find_conflicts(products, rules):
    """겹침 규칙에 걸리는 제품 쌍. 한 제품 안의 조합은 제조사가 맞춘 것으로 보고 뺀다."""
    found = []
    for i, first in enumerate(products):
        for second in products[i + 1:]:
            for rule in rules:
                a, b = rule["family_a"], rule["family_b"]
                if (a in first["families"] and b in second["families"]) or \
                        (b in first["families"] and a in second["families"]):
                    found.append({"products": [first["id"], second["id"]],
                                  "names": [first["name"], second["name"]],
                                  "families": [a, b], "severity": rule["severity"],
                                  "advice": rule["advice"], "source": rule["source"]})
    return found


def pair_rules(conflicts, duplicates, families):
    """(제품, 제품) → "avoid" 또는 "caution". 자극 성분이 겹치는 중복도 같은 때에 두지 않는다."""
    rules = {}

    def add(a, b, severity):
        if severity == "avoid" or rules.get((a, b)) != "avoid":
            rules[(a, b)] = rules[(b, a)] = severity

    for conflict in conflicts:
        add(*conflict["products"], conflict["severity"])
    for duplicate in duplicates:
        if families[duplicate["family"]]["irritation"] < 1:
            continue   # 나이아신아마이드처럼 자극이 없는 성분은 겹쳐 써도 된다. 알리기만 한다
        ids = duplicate["productIds"]
        for i, a in enumerate(ids):
            for b in ids[i + 1:]:
                add(a, b, "caution")
    return rules


def decide_usage(product, families, limits):
    """제품 하나의 쓰는 때와 횟수. 활성 계열 가운데 가장 엄한 값을 따른다."""
    actives = [families[f] for f in product["families"]]
    notes = [limits[f]["note"] for f in product["families"] if f in limits]
    item = {"product": product, "irritation": product["irritation"], "strong": product["irritation"] >= STRONG,
            "notes": notes}
    if not actives:
        # 활성 성분이 없는 기본 제품은 매일 쓴다. 선크림은 아침만이다.
        slots = ["AM"] if product["category"] == "sunscreen" else ["AM", "PM"]
        return {**item, "slots": slots, "start": 7, "target": 7}

    caps = [min(f["max_per_week"], limits.get(f["name"], {}).get("max_per_week", 7)) for f in actives]
    target = min(caps)
    start = min(min(f["start_per_week"] for f in actives), target)
    times = {f["time"] for f in actives}
    if "PM" in times:
        slots = ["PM"]
    elif "AM" in times:
        slots = ["AM"]
    elif start >= 7:
        slots = ["AM", "PM"]
    else:
        # 어느 때든 되는 자극 성분은 저녁에 쓴다. 자고 나면 진정할 시간이 있다.
        slots = ["PM"] if item["strong"] else ["AM"]
    return {**item, "slots": slots, "start": start, "target": target}


def apply_override(item, choice):
    """권장 사용법(item)에 사용자가 정한 때와 횟수를 덮어쓴다. 권장과 다르면 그 까닭을 경고로 남긴다.

    사용자가 횟수를 정하면 그 횟수로 고정한다(늘려 가는 안내를 하지 않는다).
    """
    item["suggested"] = {"slots": item["slots"], "perWeek": item["start"]}
    item["pinnedDays"] = (choice or {}).get("days") or None
    item["custom"] = bool(choice and (choice["slots"] or choice["perWeek"] or choice.get("days")))
    item["choiceWarnings"] = []
    if not item["custom"]:
        return item
    name = item["product"]["name"]
    if choice["slots"]:
        item["slots"] = choice["slots"]
        if item["strong"] and "AM" in item["slots"]:
            item["choiceWarnings"].append(f"{name}: 자극이 센 성분이라 저녁에 쓰는 것을 권합니다.")
        if item["product"]["category"] == "sunscreen" and "PM" in item["slots"]:
            item["choiceWarnings"].append(f"{name}: 선크림은 아침에 씁니다.")
    if choice["perWeek"]:
        if choice["perWeek"] > item["target"]:
            item["choiceWarnings"].append(f"{name}: 주 {choice['perWeek']}회는 권장 상한 주 {item['target']}회를 넘습니다.")
        item["start"] = item["target"] = choice["perWeek"]
    return item


def spread(count, offset):
    """주 count회를 고르게 나눈 요일 번호."""
    return sorted({(offset + round(i * 7 / count)) % 7 for i in range(count)})


def arrange_week(usage, rules, recovery_nights):
    """요일과 때에 제품을 놓는다. 매일 쓰는 것부터, 같은 횟수면 자극이 센 것부터 놓는다.

    요일 조합은 (겹침 수, 모자라는 회복 밤 수, 이미 놓인 제품 수)가 가장 작은 것을 고른다.
    """
    grid = {(day, slot): [] for day in range(7) for slot in SLOTS}
    warnings = []

    def clashes(item, days):
        count = 0
        for day in days:
            for slot in SLOTS:
                for other in grid[(day, slot)]:
                    rule = rules.get((item["product"]["id"], other["product"]["id"]))
                    if rule == "avoid" or (rule == "caution" and slot in item["slots"]):
                        count += 1
        return count

    def recovery_shortfall(item, days):
        strong = {day for day in range(7) if any(u["strong"] for u in grid[(day, "PM")])}
        if item["strong"]:
            strong |= set(days)
        return max(0, recovery_nights - (7 - len(strong)))

    def load(item, days):
        return sum(len(grid[(day, slot)]) for day in days for slot in item["slots"])

    # 사용자가 요일을 정한 제품은 그 요일에 먼저 놓고, 나머지가 그 주위로 배치된다.
    for item in sorted(usage, key=lambda u: (not u["pinnedDays"], -u["start"], -u["irritation"], u["product"]["id"])):
        if item["pinnedDays"]:
            options = [item["pinnedDays"]]
        else:
            options = [spread(item["start"], offset) for offset in range(7)]
        days = min(options, key=lambda d: (clashes(item, d), recovery_shortfall(item, d), load(item, d)))
        if clashes(item, days):
            hint = "정한 요일을 바꿔 보세요." if item["pinnedDays"] else "횟수를 줄이세요."
            warnings.append(f"{item['product']['name']}: 겹침을 피할 요일이 없어 겹치는 날이 있습니다. {hint}")
        item["days"] = days
        for day in days:
            for slot in item["slots"]:
                grid[(day, slot)].append(item)
    return grid, warnings


def pick_recovery_nights(grid, needed):
    """센 성분이 없는 밤 가운데 회복 밤을 고른다. 센 성분을 쓴 밤 바로 다음 밤을 먼저 고른다."""
    if not needed:
        return []
    strong = {day for day in range(7) if any(u["strong"] for u in grid[(day, "PM")])}
    free = [day for day in range(7) if day not in strong]
    free.sort(key=lambda day: (0 if (day - 1) % 7 in strong else 1, day))
    return sorted(free[:needed])


def one_per_slot(items):
    """한 때에 하나만 쓰는 종류는 활성 제품이 있으면 기본 제품을 뺀다. 예: 각질 토너를 쓰는 밤에는 수분 토너를 쉰다."""
    active_kinds = {u["product"]["category"] for u in items if u["product"]["families"]} & ONE_PER_SLOT
    return [u for u in items if u["product"]["families"] or u["product"]["category"] not in active_kinds]


def week_table(grid, recovery_days):
    """요일마다 아침·저녁의 종류(active, recovery, basic, empty)와 바르는 순서."""
    order = lambda u: (CATEGORY_ORDER.index(u["product"]["category"]), u["product"]["id"])
    rows = []
    for day in range(7):
        row = {"day": DAYS[day]}
        for slot in SLOTS:
            items = one_per_slot(sorted(grid[(day, slot)], key=order))
            if any(u["irritation"] >= 1 for u in items):
                kind = "active"
            elif slot == "PM" and day in recovery_days:
                kind = "recovery"
            elif items:
                kind = "basic"
            else:
                kind = "empty"
            row[slot] = {"kind": kind, "steps": [step(u["product"]) for u in items]}
        rows.append(row)
    return rows


def active_list(product):
    """제품의 활성 성분과 함량. inferred가 참이면 제품명에서 추정한 성분이다."""
    return [{"name": i["name"], "percent": i["percent"], "inferred": i["inferred"]}
            for i in product["ingredients"] if i["active"]]


def step(product):
    return {"id": product["id"], "name": product["name"], "category": product["category"], "actives": active_list(product)}


def effects_of(product):
    """제품의 효과. 성분표 순서대로 겹치지 않게 모은다."""
    return list(dict.fromkeys(e for i in product["ingredients"] for e in i["effects"]))


def recovery_info(products, recovery_days, needed):
    """회복 밤 요일과, 그 밤에 쓸 진정·장벽 제품."""
    helpers = [p for p in products if p["irritation"] == 0 and RECOVERY_EFFECTS & set(effects_of(p))]
    return {"needed": needed, "days": [DAYS[d] for d in recovery_days], "products": [p["name"] for p in helpers],
            "productIds": [p["id"] for p in helpers],
            "advice": RECOVERY_ADVICE if needed else "", "missing": bool(needed) and not helpers}


def public_usage(item):
    """화면에 보낼 제품별 사용법."""
    product = item["product"]
    ramp = ""
    if item["target"] > item["start"]:
        ramp = f"1~2주는 주 {item['start']}회. 자극이 없으면 2주마다 1회씩 늘려 주 {item['target']}회까지."
    return {"id": product["id"], "name": product["name"], "category": product["category"],
            "families": product["families"], "irritation": item["irritation"],
            "keyActives": active_list(product),
            "effects": effects_of(product), "slots": item["slots"], "days": [DAYS[d] for d in item["days"]],
            "startPerWeek": item["start"], "targetPerWeek": item["target"], "ramp": ramp, "notes": item["notes"],
            "suggested": item["suggested"], "custom": item["custom"], "pinnedDays": bool(item["pinnedDays"])}
