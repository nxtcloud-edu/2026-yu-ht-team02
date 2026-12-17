"""피부 고민에 필요한 성분을 알려 주고, 그 성분이 든 제품을 정렬해 추천한다.

판단은 DB의 고민별 성분표와 제품 정보(함량, 가격, 용량, 평점, 후기 수)로 한다. 모두 목업 값이다.
직접 등록한 제품은 평점과 가격이 없으므로 추천에서 뺀다.
"""

import db

SORTS = {
    "score": "평균적으로 좋은순",
    "percent": "고함량순",
    "value": "가성비순",
    "rating": "리뷰 평점순",
    "reviews": "후기 많은순",
}
# 평균적으로 좋은순은 후기 수를 함께 본다(베이즈 평균). 후기가 적은 제품의 평점은 전체 평균 쪽으로 당긴다.
PRIOR_REVIEWS = 300
LIMIT = 5   # 고민마다 보여 줄 제품 수

# 정렬 열쇠. 값이 없는 제품(함량을 모르거나 가격이 없는 것)은 뒤로 보낸다.
SORT_KEYS = {
    "score": lambda p: (-p["score"], -p["reviewCount"], p["id"]),
    "percent": lambda p: (p["keyPercent"] is None, -(p["keyPercent"] or 0), -p["score"], p["id"]),
    "value": lambda p: (p["pricePerMl"] is None, p["pricePerMl"] or 0, -p["score"], p["id"]),
    "rating": lambda p: (-p["rating"], -p["reviewCount"], p["id"]),
    "reviews": lambda p: (-p["reviewCount"], -p["rating"], p["id"]),
}


class RecommendError(Exception):
    """입력이 틀렸을 때 낸다."""


def recommend(conn, concern_codes, sort="score"):
    """고민마다 필요한 성분과, 그 성분이 든 제품을 정렬해 돌려준다."""
    if sort not in SORTS:
        raise RecommendError(f"정렬은 {', '.join(SORTS)} 가운데 하나입니다.")
    concerns = {c["code"]: c for c in db.concerns(conn)}
    codes = list(dict.fromkeys(concern_codes))
    unknown = [c for c in codes if c not in concerns]
    if unknown:
        raise RecommendError(f"없는 피부 고민: {unknown}")

    families = db.families(conn)
    catalog = [p for p in db.products(conn) if not p["custom"] and p["rating"] is not None]
    mean = sum(p["rating"] for p in catalog) / len(catalog) if catalog else 0
    result = []
    for code in codes:
        concern = concerns[code]
        needed = {i["name"] for i in concern["ingredients"]}
        found = [c for c in (candidate(p, needed, mean, families) for p in catalog) if c]
        found.sort(key=SORT_KEYS[sort])
        result.append({"code": code, "name": concern["name"], "ingredients": concern["ingredients"],
                       "products": found[:LIMIT], "total": len(found)})
    return {"sort": sort, "sortName": SORTS[sort], "concerns": result}


def candidate(product, needed, mean, families):
    """필요한 성분이 든 제품이면 정렬에 쓸 값을 붙여 돌려준다. 아니면 None."""
    # 제품명에서 추정한 성분은 base(사전 성분 이름)로 고민의 필요 성분과 맞춘다. 성분표의 성분은 base가 곧 이름이다.
    hits = [i for i in product["ingredients"] if i["base"] in needed]
    if not hits:
        return None
    percents = [i["percent"] for i in hits if i["percent"] is not None]
    reviews = product["reviewCount"]
    # 후기 수를 모르면(0) 평점을 그대로 쓴다. 0을 그대로 넣으면 모든 제품이 전체 평균이 되어 순서가 사라진다.
    score = product["rating"] if not reviews else (PRIOR_REVIEWS * mean + product["rating"] * reviews) / (PRIOR_REVIEWS + reviews)
    per_ml = product["price"] / product["volumeMl"] if product["price"] and product["volumeMl"] else None
    irritation = max((families[i["family"]]["irritation"] for i in product["ingredients"] if i["active"]), default=0)
    return {**product, "matched": [{"name": i["name"], "percent": i["percent"], "inferred": i["inferred"]} for i in hits],
            "keyPercent": max(percents) if percents else None, "score": round(score, 2),
            "pricePerMl": round(per_ml, 1) if per_ml is not None else None, "irritation": irritation}
