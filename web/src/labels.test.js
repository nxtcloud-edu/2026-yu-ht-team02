// labels.js의 제품 이름 표시와 찾기를 확인한다. 실행: npm test (web 폴더)
import assert from "node:assert/strict";
import { test } from "node:test";
import { matchKind, percentText, productLabel, searchProducts } from "./labels.js";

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
