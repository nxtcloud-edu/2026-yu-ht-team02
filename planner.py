"""고른 제품과 피부 타입으로 겹침을 검사하고 첫 주의 사용 계획을 만든다.

판단은 모두 DB의 규칙(성분 계열, 겹침 규칙, 피부 타입별 상한)으로 한다. AI를 부르지 않는다.

순서:
1. 제품마다 활성 성분 계열을 모은다. 기본 계열은 뺀다.
2. 겹침을 찾는다: 같은 계열이 여러 제품에 있는 중복, 겹침 규칙에 걸리는 제품 쌍.
3. 제품마다 쓰는 때(아침, 저녁)와 첫 주 횟수, 적응한 뒤 목표 횟수를 정한다.
4. 요일에 배치한다. avoid 쌍은 같은 날, caution 쌍은 같은 때에 두지 않는다.
   피할 수 없으면 배치하고 경고를 남긴다.
"""

import db

DAYS = ["월", "화", "수", "목", "금", "토", "일"]
SLOTS = ["AM", "PM"]
# 같은 때 안에서 바르는 순서
CATEGORY_ORDER = ["cleanser", "toner", "serum", "treatment", "moisturizer", "sunscreen"]
DISCLAIMER = "의료 조언이 아닙니다. 목업 규칙으로 만든 계획이며, 자극이 있으면 사용을 멈추고 전문가와 상의하세요."


class PlanError(Exception):
    """입력이 틀렸을 때 낸다."""


def make_plan(conn, product_ids, skin_type):
    """제품 번호들과 피부 타입 코드로 겹침과 주간 계획을 돌려준다."""
    if skin_type not in {s["code"] for s in db.skin_types(conn)}:
        raise PlanError(f"피부 타입 '{skin_type}'이 없습니다.")
    ids = sorted(set(product_ids))
    products = db.products(conn, ids)
    missing = sorted(set(ids) - {p["id"] for p in products})
    if missing:
        raise PlanError(f"없는 제품 번호: {missing}")

    families = db.families(conn)
    limits = db.skin_limits(conn, skin_type)
    for product in products:
        product["families"] = sorted({i["family"] for i in product["ingredients"] if i["active"]})

    duplicates = find_duplicates(products)
    conflicts = find_conflicts(products, db.conflict_rules(conn))
    usage = [decide_usage(p, families, limits) for p in products]
    schedule, warnings = arrange_week(usage, conflicts)
    return {"skinType": skin_type, "duplicates": duplicates, "conflicts": conflicts,
            "usage": [public_usage(u) for u in usage], "schedule": schedule,
            "warnings": warnings, "disclaimer": DISCLAIMER}


def find_duplicates(products):
    """같은 활성 계열이 두 제품 이상에 있으면 알린다."""
    owners = {}
    for product in products:
        for family in product["families"]:
            owners.setdefault(family, []).append(product["name"])
    return [{"family": f, "products": names} for f, names in sorted(owners.items()) if len(names) > 1]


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


def decide_usage(product, families, limits):
    """제품 하나의 쓰는 때와 횟수. 활성 계열 가운데 가장 엄한 값을 따른다."""
    actives = [families[f] for f in product["families"]]
    notes = [limits[f]["note"] for f in product["families"] if f in limits]
    if not actives:
        # 활성 성분이 없는 기본 제품은 매일 쓴다. 선크림은 아침만이다.
        slots = ["AM"] if product["category"] == "sunscreen" else ["AM", "PM"]
        return {"product": product, "slots": slots, "start": 7, "target": 7, "notes": notes}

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
        slots = ["PM"] if max(f["irritation"] for f in actives) >= 2 else ["AM"]
    return {"product": product, "slots": slots, "start": start, "target": target, "notes": notes}


def spread(count, offset):
    """주 count회를 고르게 나눈 요일 번호."""
    return sorted({(offset + round(i * 7 / count)) % 7 for i in range(count)})


def arrange_week(usage, conflicts):
    """요일과 때에 제품을 놓는다. 매일 쓰는 것부터, 횟수가 적고 자극이 센 것은 그다음에 놓는다."""
    rules = {}
    for c in conflicts:
        a, b = c["products"]
        # 한 쌍에 규칙이 여럿이면 더 엄한 avoid를 남긴다.
        worse = "avoid" if "avoid" in (c["severity"], rules.get((a, b))) else "caution"
        rules[(a, b)] = rules[(b, a)] = worse
    grid = {(d, s): [] for d in range(7) for s in SLOTS}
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

    order = sorted(usage, key=lambda u: (-u["start"], u["product"]["id"]))
    for item in order:
        options = [spread(item["start"], offset) for offset in range(7)]
        load = lambda days: sum(len(grid[(d, s)]) for d in days for s in item["slots"])
        days = min(options, key=lambda days: (clashes(item, days), load(days)))
        if clashes(item, days):
            warnings.append(f"{item['product']['name']}: 겹침을 피할 요일이 없어 겹치는 날이 있습니다. 횟수를 줄이세요.")
        item["days"] = days
        for day in days:
            for slot in item["slots"]:
                grid[(day, slot)].append(item)

    schedule = []
    for day in range(7):
        row = {"day": DAYS[day]}
        for slot in SLOTS:
            items = sorted(grid[(day, slot)], key=lambda u: (CATEGORY_ORDER.index(u["product"]["category"]),
                                                            u["product"]["id"]))
            row[slot] = [{"id": u["product"]["id"], "name": u["product"]["name"]} for u in items]
        schedule.append(row)
    return schedule, warnings


def public_usage(item):
    """화면에 보낼 제품별 사용법."""
    product = item["product"]
    ramp = ""
    if item["target"] > item["start"]:
        ramp = f"1~2주는 주 {item['start']}회. 자극이 없으면 2주마다 1회씩 늘려 주 {item['target']}회까지."
    return {"id": product["id"], "name": product["name"], "category": product["category"],
            "families": product["families"], "slots": item["slots"], "days": [DAYS[d] for d in item["days"]],
            "startPerWeek": item["start"], "targetPerWeek": item["target"], "ramp": ramp, "notes": item["notes"]}
