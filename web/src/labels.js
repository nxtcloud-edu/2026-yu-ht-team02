// 화면에 쓰는 이름과 작은 표시 함수. 코드 값은 server.py가 보내는 값과 같다.

export const CATEGORIES = {
  cleanser: "클렌저", toner: "토너", serum: "세럼", treatment: "약국템", moisturizer: "보습", sunscreen: "선크림",
};
export const SLOTS = ["AM", "PM"];
export const DAY_LETTERS = ["M", "T", "W", "T", "F", "S", "S"];
export const DAY_NAMES = ["월요일", "화요일", "수요일", "목요일", "금요일", "토요일", "일요일"];
export const SLOT_NAMES = { AM: "아침", PM: "저녁" };
export const KIND_NAMES = { active: "활성 성분 쓰는 때", recovery: "회복 루틴", basic: "기본 루틴", empty: "쓰는 제품 없음" };
export const SEVERITY = { avoid: "같은 날 금지", caution: "같은 때 주의" };
export const UNKNOWN_FAMILY = "미확인";
export const SENSITIVE = "sensitive";
export const DEFAULT_DISCLAIMER = "의료 조언이 아닙니다. 지금 들어 있는 제품과 규칙은 모두 검증 전의 목업 데이터입니다.";

// 성분 이름과 함량. 성분표가 없어 제품명에서 추정한 성분(inferred)은 "(추정)"을 붙인다.
export const percentText = (ingredient) =>
  (ingredient.percent == null ? ingredient.name : `${ingredient.name} ${ingredient.percent}%`)
  + (ingredient.inferred ? " (추정)" : "");
export const effectsOf = (product) => [...new Set(product.ingredients.flatMap((i) => i.effects))];
export const won = (amount) => `${Math.round(amount).toLocaleString("ko-KR")}원`;
export const normalize = (text) => String(text || "").toLowerCase().replace(/[\s\-_·()]/g, "");

// 제품 이름은 어디서나 "브랜드 제품명" 한 가지 꼴로 쓴다. 제품명이 이미 브랜드로 시작하면 그대로 둔다.
export function productLabel(product) {
  const brand = String(product.brand || "").trim();
  const name = String(product.name || "").trim();
  return !brand || normalize(name).startsWith(normalize(brand)) ? name : `${brand} ${name}`;
}

// 찾기 결과가 왜 걸렸는지. 숫자가 작을수록 먼저 보인다.
export const MATCH = { exact: 0, prefix: 1, name: 2, brand: 3, ingredient: 4 };
export const MATCH_NAMES = { exact: "이름 일치", prefix: "이름으로 시작", name: "이름에 포함", brand: "브랜드", ingredient: "성분에 포함" };

// 제품 하나가 검색어와 어떻게 맞는지. 맞지 않으면 null.
// 이름(브랜드 제품명, 제품명)이 그대로 맞는 것을 가장 앞에 두고, 이름 일부, 브랜드, 성분(한글명·INCI) 순으로 본다.
export function matchKind(product, query) {
  const q = normalize(query);
  if (!q) return null;
  const label = normalize(productLabel(product));
  const name = normalize(product.name);
  const brand = normalize(product.brand);
  if (q === label || q === name) return "exact";
  // 브랜드만 적은 검색("샘플")은 브랜드 일치다. 브랜드 뒤의 제품명까지 이어서 적었을 때만 이름으로 본다.
  if (name.startsWith(q) || (label.startsWith(q) && q.length > brand.length)) return "prefix";
  if (name.includes(q) || (label.includes(q) && !brand.includes(q))) return "name";
  if (brand.includes(q)) return "brand";
  if (product.ingredients.some((i) => normalize(i.name).includes(q) || normalize(i.inci).includes(q))) return "ingredient";
  return null;
}

// ---- 루틴 만들기 ----
// 스킨케어 단계. 세안부터 바르는 순서이고, 서버(routine.py)의 STEPS와 같은 category 값을 쓴다.
export const ROUTINE_STEPS = [
  { code: "cleanser", name: "세안", hint: "피부를 씻어 내는 첫 단계예요" },
  { code: "toner", name: "토너", hint: "세안 뒤 결을 정돈하고 수분을 채워요" },
  { code: "serum", name: "에센스·세럼", hint: "고민에 맞는 성분을 집중해서 더해요" },
  { code: "treatment", name: "트리트먼트", hint: "스팟 케어나 각질 관리처럼 필요할 때 더해요" },
  { code: "moisturizer", name: "보습", hint: "크림·로션으로 수분이 날아가지 않게 막아요" },
  { code: "sunscreen", name: "자외선 차단", hint: "아침에 마지막으로 발라요" },
];
// 성분 하나를 "...에 좋아요"로 설명한다. 고른 고민에 필요한 성분이면 그 고민을 먼저, 아니면 DB의 효과를 쓴다.
// 반환: {title: "여드름·피지·모공에 좋아요", detail: "여드름균을 줄인다"} (모르면 빈 글)
export function ingredientBlurb(ingredient, myConcerns = []) {
  const mine = ingredient.concerns.filter((c) => myConcerns.includes(c.code));
  const concerns = mine.length ? mine : ingredient.concerns;
  if (concerns.length) {
    return { title: `${concerns.map((c) => c.name).join(", ")}에 좋아요`, detail: concerns[0].why };
  }
  if (ingredient.effects.length) return { title: `${ingredient.effects.join(", ")}에 좋아요`, detail: "" };
  return { title: "기본 성분이에요", detail: "" };
}
// 고른 고민에 필요한 성분(위)과 그 밖의 효과 있는 성분(아래)으로 나눈다. 효과도 고민도 없는 성분(정제수 등)은 뺀다.
export function groupIngredients(ingredients, myConcerns) {
  const related = ingredients.filter((i) => i.concerns.some((c) => myConcerns.includes(c.code)));
  const others = ingredients.filter((i) => !related.includes(i) && (i.effects.length || i.concerns.length));
  return { related, others };
}
// ---- 요일·낮밤 지정 ----
// 제품마다 사용자가 정한 때(slots: AM·PM)와 요일(days: 0=월 ~ 6=일)을 routine.overrides[제품 번호]에 둔다. 비어 있는 칸은 "자동"이다.
export const WEEKDAYS = ["월", "화", "수", "목", "금", "토", "일"];
// 저장해 둔 지정 가운데 지금 단계에 들어 있는 제품의 것만, 값이 올바른 것만 남긴다.
export function cleanOverrides(overrides, steps) {
  const chosen = new Set(Object.values(steps || {}));
  const out = {};
  for (const [id, value] of Object.entries(overrides && typeof overrides === "object" ? overrides : {})) {
    if (!chosen.has(Number(id)) || !value || typeof value !== "object") continue;
    const slots = ["AM", "PM"].filter((s) => Array.isArray(value.slots) && value.slots.includes(s));
    const days = [...new Set((Array.isArray(value.days) ? value.days : []).filter((d) => Number.isInteger(d) && d >= 0 && d <= 6))].sort();
    if (slots.length || days.length) out[id] = { ...(slots.length && { slots }), ...(days.length && { days }) };
  }
  return out;
}
// 서버(/api/plan)에 보낼 꼴. 비어 있는 지정은 보내지 않는다.
export const overridesForServer = (overrides) =>
  Object.fromEntries(Object.entries(overrides || {}).filter(([, v]) => v && (v.slots?.length || v.days?.length)));
// 한 제품의 때나 요일 칸 하나를 켜고 끈다. 마지막 칸을 끄면 그 칸은 자동으로 돌아가고, 둘 다 비면 제품의 지정이 사라진다.
export function toggleChoice(overrides, productId, field, value) {
  const now = overrides[productId] || {};
  const list = now[field] || [];
  const next = list.includes(value) ? list.filter((x) => x !== value) : [...list, value].sort();
  const merged = { ...now, [field]: next };
  if (!next.length) delete merged[field];
  const rest = { ...overrides };
  if (Object.keys(merged).length) rest[productId] = merged; else delete rest[productId];
  return rest;
}
// 추천(schedule 항목)을 그 제품의 지정으로 적용한다.
export const applyRecommendation = (overrides, item) => ({ ...overrides, [item.productId]: { slots: [...item.slots], days: [...item.days] } });
// 지정이 추천과 같은지(같으면 "추천대로"로 보인다).
export function matchesRecommendation(choice, item) {
  const same = (a = [], b = []) => a.length === b.length && a.every((x, i) => x === b[i]);
  return Boolean(choice) && same(choice.slots, item.slots) && same(choice.days, item.days);
}
// 때와 요일을 사람이 읽는 글로: "저녁 · 월·금".
export function whenText(slots, days) {
  const time = !slots?.length ? "" : slots.length === 2 ? "아침·저녁" : slots[0] === "AM" ? "아침" : "저녁";
  const week = !days?.length ? "" : days.length === 7 ? "매일" : days.map((d) => WEEKDAYS[d]).join("·");
  return [time, week].filter(Boolean).join(" · ");
}
// 예전 화면은 "내 화장품"을 번호 목록(owned)으로 저장했다. 이제는 단계(종류)마다 하나라서, 종류별로 먼저 나온 한 개씩만 옮긴다.
// 카탈로그에 없는 번호는 뺀다.
export function migrateOwned(owned, products) {
  const byId = new Map(products.map((p) => [p.id, p]));
  const steps = {};
  for (const id of Array.isArray(owned) ? owned : []) {
    const product = byId.get(id);
    if (product && !(product.category in steps)) steps[product.category] = id;
  }
  return steps;
}
// 단계별로 고른 제품 번호 중 아직 카탈로그에 있고 그 단계(category)가 맞는 것만 남긴다.
export function cleanSteps(steps, products) {
  const byId = new Map(products.map((p) => [p.id, p]));
  return Object.fromEntries(Object.entries(steps || {}).filter(([code, id]) => byId.get(id)?.category === code));
}
// 보드는 아침 열과 저녁 열이 따로 있어서 한 주가 14개 열(슬라이드)이다.
// 월 아침(0) → 월 저녁(1) → 화 아침(2) … → 일 저녁(13).
export const SLIDE_COUNT = DAY_NAMES.length * SLOTS.length;
export const slideIndex = ({ day, slot }) => day * SLOTS.length + SLOTS.indexOf(slot);
export const slideAt = (index) => ({ day: Math.floor(index / SLOTS.length), slot: SLOTS[index % SLOTS.length] });
// delta만큼 앞뒤로 옮긴 {day, slot}을 돌려준다. 끝에서는 반대쪽 끝으로 이어진다.
export const stepSlide = (focus, delta) => slideAt((((slideIndex(focus) + delta) % SLIDE_COUNT) + SLIDE_COUNT) % SLIDE_COUNT);
// 제품 한 줄에 보일 사실(가격, 용량, 평점). 모르는 값(비어 있거나 0 이하)은 뺀다.
export function productFacts(product) {
  const facts = [];
  if (product.price > 0) facts.push(won(product.price));
  if (product.volumeMl > 0) facts.push(`${product.volumeMl}ml`);
  if (product.rating > 0) facts.push(`★ ${Number(product.rating.toFixed(2))}`);
  return facts;
}
// 찾기 결과를 종류(category)별로 센다. 모든 종류가 키로 들어 있다(없으면 0).
export function countByCategory(hits) {
  const counts = Object.fromEntries(Object.keys(CATEGORIES).map((code) => [code, 0]));
  for (const { product } of hits) if (product.category in counts) counts[product.category] += 1;
  return counts;
}
// 종류로 좁힌다. category가 비어 있으면 그대로 돌려준다.
export const filterByCategory = (hits, category) => (category ? hits.filter((h) => h.product.category === category) : hits);
// 검색어에 맞는 제품을 [{product, kind}] 로 돌려준다. 검색어가 없으면 모두(kind는 null)이고, 같은 순위 안에서는 원래 순서를 지킨다.
export function searchProducts(products, query) {
  if (!normalize(query)) return products.map((product) => ({ product, kind: null }));
  return products
    .map((product, order) => ({ product, kind: matchKind(product, query), order }))
    .filter((hit) => hit.kind)
    .sort((a, b) => MATCH[a.kind] - MATCH[b.kind] || a.order - b.order)
    .map(({ product, kind }) => ({ product, kind }));
}
