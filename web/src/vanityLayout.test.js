import assert from "node:assert/strict";
import test from "node:test";
import { HEIGHT_CM, heightCm, layoutRows } from "./vanityLayout.js";

test("키는 모양별 기본값에 용량을 세제곱근으로 반영한다", () => {
  assert.equal(heightCm("tube", "cleanser", 60), HEIGHT_CM.tube);
  assert.ok(heightCm("tube", "cleanser", 120) > HEIGHT_CM.tube);
  assert.ok(heightCm("tube", "cleanser", 20) < HEIGHT_CM.tube);
});

test("용량이 극단적이어도 키는 0.8~1.25배 안이다", () => {
  assert.equal(heightCm("bottle", "toner", 100000), HEIGHT_CM.bottle * 1.25);
  assert.equal(heightCm("bottle", "toner", 0.001), HEIGHT_CM.bottle * 0.8);
});

test("모양을 모르면 종류로, 용량이 없으면 기본 키로 짐작한다", () => {
  assert.equal(heightCm(undefined, "moisturizer", null), HEIGHT_CM.jar);
  assert.equal(heightCm(undefined, "unknown", undefined), 12);
});

test("한 줄에 들어가면 가운데 맞춤으로 간격을 두고 놓는다", () => {
  const placed = layoutRows([6, 6, 6], { limit: 100, gap: 4 });
  assert.deepEqual(placed.map((p) => p.row), [0, 0, 0]);
  assert.deepEqual(placed.map((p) => p.x), [-10, 0, 10]);
});

test("제품이 하나면 가운데에 놓는다", () => {
  assert.deepEqual(layoutRows([8]), [{ row: 0, x: 0 }]);
});

test("한 줄이 차면 다음 줄로 넘기고 입력 순서를 지킨다", () => {
  const placed = layoutRows([40, 40, 40], { limit: 90, gap: 4 });
  assert.deepEqual(placed.map((p) => p.row), [0, 0, 1]);
  assert.equal(placed[2].x, 0);
  assert.ok(placed[0].x < placed[1].x);
});

test("한 줄보다 넓은 제품도 혼자 한 줄에 놓는다", () => {
  const placed = layoutRows([120, 10], { limit: 100, gap: 4 });
  assert.deepEqual(placed.map((p) => p.row), [0, 1]);
});

test("제품이 없으면 빈 목록이다", () => {
  assert.deepEqual(layoutRows([]), []);
});
