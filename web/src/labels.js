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
