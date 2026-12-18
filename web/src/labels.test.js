// labels.js의 제품 이름 표시와 찾기를 확인한다. 실행: npm test (web 폴더)
import assert from "node:assert/strict";
import { test } from "node:test";
import { countByCategory, filterByCategory, matchKind, percentText, productFacts, productLabel, searchProducts, ROUTINE_STEPS, SLIDE_COUNT, cleanSteps, groupIngredients, migrateOwned, ingredientBlurb, slideAt, slideIndex, stepSlide } from "./labels.js";

const ing = (name, inci = "") => ({ name, inci });
const retinol = { id: 1, brand: "샘플더마", name: "레티놀 0.3% 세럼", ingredients: [ing("레티놀", "Retinol"), ing("글리세린", "Glycerin")] };
const toner = { id: 2, brand: "가상코스메", name: "병풀 수분 토너", ingredients: [ing("병풀추출물"), ing("레티놀", "Retinol")] };
const retinolLow = { id: 3, brand: "모의랩", name: "레티놀 0.1% 입문 세럼", ingredients: [ing("레티놀", "Retinol")] };
const all = [toner, retinolLow, retinol];

test("제품 이름은 브랜드와 제품명을 한 가지 꼴로 쓴다", () => {
  assert.equal(productLabel(retinol), "샘플더마 레티놀 0.3% 세럼");
  assert.equal(productLabel({ brand: "닥터지", name: "닥터지 레드 블레미쉬" }), "닥터지 레드 블레미쉬");
  assert.equal(productLabel({ brand: "", name: "이름만" }), "이름만");
});

test("이름이 그대로 맞는 제품이 가장 먼저 나온다", () => {
  assert.equal(matchKind(retinol, "레티놀 0.3% 세럼"), "exact");
  assert.equal(matchKind(retinol, "샘플더마 레티놀0.3%세럼"), "exact");
  assert.equal(searchProducts(all, "레티놀 0.3% 세럼")[0].product.id, 1);
});

test("이름, 브랜드, 성분 순서로 찾는다", () => {
  assert.equal(matchKind(retinolLow, "레티놀"), "prefix");
  assert.equal(matchKind(retinol, "0.3% 세럼"), "name");
  assert.equal(matchKind(retinol, "샘플"), "brand");
  assert.equal(matchKind(retinol, "샘플더마 레티놀"), "prefix");
  assert.equal(matchKind(toner, "Retinol"), "ingredient");
  const hits = searchProducts(all, "레티놀");
  assert.deepEqual(hits.map((h) => [h.product.id, h.kind]), [[3, "prefix"], [1, "prefix"], [2, "ingredient"]]);
});

test("제품명에서 추정한 성분에는 (추정)을 붙인다", () => {
  assert.equal(percentText({ name: "레티날", percent: 0.03, inferred: true }), "레티날 0.03% (추정)");
  assert.equal(percentText({ name: "글리세린", percent: null, inferred: false }), "글리세린");
});

test("맞지 않으면 빠지고, 검색어가 없으면 모두 원래 순서로 나온다", () => {
  assert.deepEqual(searchProducts(all, "없는제품"), []);
  assert.deepEqual(searchProducts(all, "  ").map((h) => h.product.id), [2, 3, 1]);
});
test("제품 한 줄에는 아는 값만 가격, 용량, 평점 순으로 붙는다", () => {
  assert.deepEqual(productFacts({ price: 24000, volumeMl: 30, rating: 4.4 }), ["24,000원", "30ml", "★ 4.4"]);
  assert.deepEqual(productFacts({ price: 15000, volumeMl: 80.5, rating: 4.63 }), ["15,000원", "80.5ml", "★ 4.63"]);
  assert.deepEqual(productFacts({ price: null, volumeMl: null, rating: null }), []);
  assert.deepEqual(productFacts({ price: 0, volumeMl: 0, rating: 0 }), []);
  assert.deepEqual(productFacts({ price: 9000, volumeMl: null, rating: 4.0 }), ["9,000원", "★ 4"]);
});
test("종류별 개수는 모든 종류를 0부터 세고, 종류로 좁힐 수 있다", () => {
  const mixed = [{ ...retinol, category: "serum" }, { ...toner, category: "toner" }, { ...retinolLow, category: "serum" }];
  const hits = searchProducts(mixed, "");
  assert.deepEqual(countByCategory(hits), { cleanser: 0, toner: 1, serum: 2, treatment: 0, moisturizer: 0, sunscreen: 0 });
  assert.deepEqual(filterByCategory(hits, "serum").map((h) => h.product.id), [1, 3]);
  assert.equal(filterByCategory(hits, "").length, 3);
  assert.deepEqual(filterByCategory(hits, "sunscreen"), []);
  // 검색어를 적으면 그 결과 안에서 센다
  assert.deepEqual(countByCategory(searchProducts(mixed, "레티놀")), { cleanser: 0, toner: 1, serum: 2, treatment: 0, moisturizer: 0, sunscreen: 0 });
  assert.equal(countByCategory(searchProducts(mixed, "병풀")).toner, 1);
  assert.equal(countByCategory(searchProducts(mixed, "병풀")).serum, 0);
});
test("슬라이드는 요일 7 x 아침·저녁 14단계를 한 칸씩 넘기고 끝에서 이어진다", () => {
  assert.deepEqual(stepSlide({ day: 0, slot: "AM" }, 1), { day: 0, slot: "PM" });
  assert.deepEqual(stepSlide({ day: 0, slot: "PM" }, 1), { day: 1, slot: "AM" });
  assert.deepEqual(stepSlide({ day: 4, slot: "AM" }, -1), { day: 3, slot: "PM" });
  assert.deepEqual(stepSlide({ day: 0, slot: "AM" }, -1), { day: 6, slot: "PM" });
  assert.deepEqual(stepSlide({ day: 6, slot: "PM" }, 1), { day: 0, slot: "AM" });
  assert.deepEqual(stepSlide({ day: 2, slot: "PM" }, 14), { day: 2, slot: "PM" });
  assert.deepEqual(stepSlide({ day: 2, slot: "AM" }, -15), { day: 1, slot: "PM" });
  // 14번 앞으로 가면 모든 단계를 한 번씩 지나 제자리로 온다
  let at = { day: 0, slot: "AM" };
  const seen = new Set();
  for (let i = 0; i < 14; i++) { seen.add(`${at.day}${at.slot}`); at = stepSlide(at, 1); }
  assert.equal(seen.size, 14);
  assert.deepEqual(at, { day: 0, slot: "AM" });
});
test("열 번호는 월 아침 0부터 일 저녁 13까지이고 요일·때와 서로 바꿀 수 있다", () => {
  assert.equal(SLIDE_COUNT, 14);
  assert.equal(slideIndex({ day: 0, slot: "AM" }), 0);
  assert.equal(slideIndex({ day: 0, slot: "PM" }), 1);
  assert.equal(slideIndex({ day: 4, slot: "AM" }), 8);
  assert.equal(slideIndex({ day: 6, slot: "PM" }), 13);
  assert.deepEqual(slideAt(0), { day: 0, slot: "AM" });
  assert.deepEqual(slideAt(9), { day: 4, slot: "PM" });
  assert.deepEqual(slideAt(13), { day: 6, slot: "PM" });
  for (let i = 0; i < SLIDE_COUNT; i++) assert.equal(slideIndex(slideAt(i)), i);
});
const salicylic = { name: "살리실산", effects: ["각질정리", "피지조절"],
  concerns: [{ code: "acne", name: "여드름", why: "모공 속 피지를 녹여 막힘을 줄인다" }, { code: "pores", name: "피지·모공", why: "모공 속 피지를 녹인다" }] };
const panthenol = { name: "판테놀", effects: ["진정"], concerns: [] };
const water = { name: "정제수", effects: [], concerns: [] };
test("성분 설명은 고른 고민을 먼저, 없으면 전체 고민, 그것도 없으면 효과로 \"...에 좋아요\"를 만든다", () => {
  assert.deepEqual(ingredientBlurb(salicylic, ["pores"]), { title: "피지·모공에 좋아요", detail: "모공 속 피지를 녹인다" });
  assert.deepEqual(ingredientBlurb(salicylic, ["acne", "pores"]), { title: "여드름, 피지·모공에 좋아요", detail: "모공 속 피지를 녹여 막힘을 줄인다" });
  assert.equal(ingredientBlurb(salicylic, ["tone"]).title, "여드름, 피지·모공에 좋아요");   // 고른 고민과 안 겹치면 원래 고민
  assert.deepEqual(ingredientBlurb(panthenol, []), { title: "진정에 좋아요", detail: "" });
  assert.equal(ingredientBlurb(water, []).title, "기본 성분이에요");
});
test("성분은 고른 고민에 필요한 것이 위, 나머지는 효과 있는 것만 아래에 둔다", () => {
  const { related, others } = groupIngredients([salicylic, panthenol, water], ["acne"]);
  assert.deepEqual(related.map((i) => i.name), ["살리실산"]);
  assert.deepEqual(others.map((i) => i.name), ["판테놀"]);   // 정제수는 뺀다
  assert.deepEqual(groupIngredients([salicylic], []).related, []);
});
test("루틴 단계는 세안부터 바르는 순서로 여섯 가지이고, 고른 제품은 단계가 맞는 것만 남긴다", () => {
  assert.deepEqual(ROUTINE_STEPS.map((s) => s.code), ["cleanser", "toner", "serum", "treatment", "moisturizer", "sunscreen"]);
  assert.equal(ROUTINE_STEPS[0].name, "세안");
  const products = [{ id: 1, category: "cleanser" }, { id: 2, category: "toner" }];
  assert.deepEqual(cleanSteps({ cleanser: 1, toner: 1, serum: 2, sunscreen: 99 }, products), { cleanser: 1 });
  assert.deepEqual(cleanSteps(undefined, products), {});
});
test("예전에 저장한 내 화장품은 종류별로 한 개씩 단계로 옮기고, 없는 제품은 뺀다", () => {
  const products = [{ id: 1, category: "cleanser" }, { id: 2, category: "toner" }, { id: 3, category: "toner" }, { id: 4, category: "serum" }];
  assert.deepEqual(migrateOwned([2, 1, 3, 4, 99], products), { toner: 2, cleanser: 1, serum: 4 });   // 같은 종류는 먼저 나온 것만
  assert.deepEqual(migrateOwned([], products), {});
  assert.deepEqual(migrateOwned(undefined, products), {});
  assert.deepEqual(migrateOwned("x", products), {});
});
