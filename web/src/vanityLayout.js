// 화장대 위 제품의 크기와 자리를 정하는 계산. three.js를 쓰지 않아서 node --test로 확인한다.
// 길이 단위는 cm다(화장대 상판 윗면이 y=0).
// 스토리지의 3D 모델(.glb)은 키가 약 1로 맞춰져 있어서 제품마다 실제 키 비슷하게 다시 키워 준다.
export const HEIGHT_CM = {
  tube: 13, bottle: 15, pump: 16, dropper: 10, jar: 5, pouch: 14, sunstick: 9, spray: 14, airless: 12, applicator: 10,
};
// manifest.json이 없을 때 쓰는 종류별 기본 모양
export const CATEGORY_SHAPE = {
  cleanser: "tube", toner: "bottle", serum: "dropper", treatment: "tube", moisturizer: "jar", sunscreen: "tube",
};
export const CATEGORY_COLOR = {
  cleanser: "#9db7c9", toner: "#b9cfa8", serum: "#e2c16f", treatment: "#c9a7b8", moisturizer: "#e8dfd0", sunscreen: "#f0b36a",
};
const FALLBACK_HEIGHT = 12;
const REFERENCE_ML = 60;   // 이 용량이면 기본 키. 용량이 크면 조금 커지고 작으면 조금 작아진다(세제곱근)
const MIN_SCALE = 0.8;
const MAX_SCALE = 1.25;

// 제품 하나의 키(cm). shape은 manifest의 archetype, 없으면 종류(category)에서 짐작한다.
export function heightCm(shape, category, volumeMl) {
  const base = HEIGHT_CM[shape] ?? HEIGHT_CM[CATEGORY_SHAPE[category]] ?? FALLBACK_HEIGHT;
  const ml = Number(volumeMl);
  if (!(ml > 0)) return base;
  const scale = Math.min(Math.max(Math.cbrt(ml / REFERENCE_ML), MIN_SCALE), MAX_SCALE);
  return base * scale;
}

// 제품들을 넓이(cm) 순서대로 왼쪽에서 오른쪽으로 놓고, 한 줄에 limit을 넘기면 다음 줄(뒤쪽)로 넘긴다.
// 줄마다 가운데 맞춤이다. 돌려주는 값은 입력과 같은 순서의 {row, x}.
export function layoutRows(widths, { limit = 100, gap = 4 } = {}) {
  const rows = [];
  widths.forEach((width, index) => {
    const last = rows[rows.length - 1];
    const used = last ? last.used + gap + width : 0;
    if (last && used <= limit) {
      last.items.push({ index, width });
      last.used = used;
    } else {
      rows.push({ items: [{ index, width }], used: width });
    }
  });
  const placed = new Array(widths.length);
  rows.forEach((row, rowIndex) => {
    let left = -row.used / 2;
    row.items.forEach(({ index, width }) => {
      placed[index] = { row: rowIndex, x: left + width / 2 };
      left += width + gap;
    });
  });
  return placed;
}
