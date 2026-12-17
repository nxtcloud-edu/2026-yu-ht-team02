// Skinary 화면. server.py의 API를 부른다.
// 흐름: 피부 타입과 제품 목록을 읽는다 → 사용자가 제품을 고른다 → /api/plan으로 겹침과 주간 계획을 받아 그린다.
// 고른 제품과 피부 타입은 이 브라우저(localStorage)에 남긴다.

const $ = (id) => document.getElementById(id);
const CATEGORIES = { cleanser: "클렌저", toner: "토너", serum: "세럼", treatment: "약국템", moisturizer: "보습", sunscreen: "선크림" };
const SLOT_NAMES = { AM: "아침", PM: "저녁" };
const SEVERITY = { avoid: "같은 날 금지", caution: "같은 때 주의" };
const SAVED = "skinary";

const S = {
  products: [],
  picked: new Set(),
  skinType: "combination",
  query: "",
};

async function api(method, path, body) {
  const res = await fetch(path, {
    method,
    headers: body ? { "Content-Type": "application/json" } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || res.statusText);
  return data;
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function save() {
  localStorage.setItem(SAVED, JSON.stringify({ picked: [...S.picked], skinType: S.skinType }));
}

function restore() {
  try {
    const saved = JSON.parse(localStorage.getItem(SAVED) || "{}");
    const known = new Set(S.products.map((p) => p.id));
    S.picked = new Set((saved.picked || []).filter((id) => known.has(id)));
    if (saved.skinType) S.skinType = saved.skinType;
  } catch { /* 깨진 값이면 처음 상태로 둔다 */ }
}

// ---- 피부 타입 ----

function renderSkinTypes(types) {
  const box = $("skin-types");
  box.innerHTML = "";
  if (!types.some((t) => t.code === S.skinType)) S.skinType = types[0].code;
  for (const type of types) {
    const label = el("label");
    const input = el("input");
    input.type = "radio";
    input.name = "skin";
    input.value = type.code;
    input.checked = type.code === S.skinType;
    input.onchange = () => { S.skinType = type.code; save(); refresh(); };
    label.append(input, el("span", "", type.name));
    box.append(label);
  }
}

// ---- 제품 고르기 ----

function matches(product) {
  const q = S.query.trim().toLowerCase();
  if (!q) return true;
  const words = [product.brand, product.name, ...product.ingredients.flatMap((i) => [i.name, i.inci, i.family])];
  return words.some((w) => w.toLowerCase().includes(q));
}

function renderProducts() {
  const list = $("product-list");
  list.innerHTML = "";
  const shown = S.products.filter(matches);
  if (!shown.length) list.append(el("p", "empty", "찾는 제품이 없습니다."));
  for (const [key, title] of Object.entries(CATEGORIES)) {
    const items = shown.filter((p) => p.category === key);
    if (!items.length) continue;
    const group = el("div");
    group.append(el("div", "group-title", title));
    for (const product of items) group.append(productCard(product));
    list.append(group);
  }
  $("picked-count").textContent = `${S.picked.size}개`;
}

function productCard(product) {
  const picked = S.picked.has(product.id);
  const card = el("div", "product" + (picked ? " picked" : ""));
  const row = el("label", "product-row");
  const box = el("input");
  box.type = "checkbox";
  box.checked = picked;
  box.onchange = () => {
    if (box.checked) S.picked.add(product.id); else S.picked.delete(product.id);
    save();
    renderProducts();
    refresh();
  };
  const text = el("div");
  text.append(el("div", "product-name", product.name), el("div", "muted small", product.brand));
  row.append(box, text);
  card.append(row);
  // 성분표: 활성 성분은 계열과 함께 강조한다
  const chips = el("div", "ingredients");
  for (const ing of product.ingredients) {
    const chip = el("span", "chip" + (ing.active ? " active" : ""), ing.active ? `${ing.name} · ${ing.family}` : ing.name);
    chip.title = ing.inci;
    chips.append(chip);
  }
  card.append(chips);
  return card;
}

$("search").addEventListener("input", (event) => { S.query = event.target.value; renderProducts(); });

// ---- 결과 ----

function warning(kind, tag, title, body) {
  const box = el("div", "warning " + kind);
  const head = el("b");
  if (tag) head.append(el("span", "tag", tag));
  head.append(title);
  box.append(head);
  if (body) box.append(el("div", "", body));
  return box;
}

function renderWarnings(plan) {
  const box = $("warnings");
  box.innerHTML = "";
  for (const c of plan.conflicts) {
    box.append(warning(c.severity, SEVERITY[c.severity], `${c.names[0]} + ${c.names[1]} (${c.families.join(" · ")})`,
                       `${c.advice} 근거: ${c.source}`));
  }
  for (const d of plan.duplicates) {
    box.append(warning("info", "중복", `${d.family}이(가) ${d.products.length}개 제품에 있습니다`, d.products.join(", ")));
  }
  for (const w of plan.warnings) box.append(warning("caution", "배치", w));
  if (!box.children.length) box.append(warning("ok", "", "겹치는 성분이 없습니다."));
}

function renderWeek(plan) {
  const table = $("week");
  table.innerHTML = "";
  const actives = new Set(plan.usage.filter((u) => u.families.length).map((u) => u.id));
  const head = el("tr");
  head.append(el("th"));
  for (const row of plan.schedule) head.append(el("th", "", row.day));
  const thead = el("thead");
  thead.append(head);
  const tbody = el("tbody");
  for (const slot of ["AM", "PM"]) {
    const tr = el("tr");
    tr.append(el("th", "", SLOT_NAMES[slot]));
    for (const row of plan.schedule) {
      const td = el("td");
      if (row[slot].length) {
        const ol = el("ol");
        for (const p of row[slot]) ol.append(el("li", actives.has(p.id) ? "active" : "", p.name));
        td.append(ol);
      }
      tr.append(td);
    }
    tbody.append(tr);
  }
  table.append(thead, tbody);
}

function renderUsage(plan) {
  const box = $("usage");
  box.innerHTML = "";
  for (const u of plan.usage) {
    const item = el("div", "usage-item");
    const when = u.slots.map((s) => SLOT_NAMES[s]).join(", ");
    const often = u.startPerWeek >= 7 ? "매일" : `주 ${u.startPerWeek}회 (${u.days.join(", ")})`;
    item.append(el("b", "", u.name), el("span", "muted", `${when} · ${often}`));
    if (u.families.length) item.append(el("div", "muted small", `활성 성분: ${u.families.join(", ")}`));
    if (u.ramp) item.append(el("div", "small", u.ramp));
    for (const note of u.notes) item.append(el("div", "muted small", note));
    box.append(item);
  }
}

function renderEmpty(message) {
  $("warnings").innerHTML = "";
  $("warnings").append(el("p", "empty", message));
  $("week").innerHTML = "";
  $("usage").innerHTML = "";
}

// 고른 제품이나 피부 타입이 바뀌면 계획을 다시 받는다. 늦게 온 옛 응답은 버린다.
let latest = 0;
async function refresh() {
  const ticket = ++latest;
  if (!S.picked.size) return renderEmpty("왼쪽에서 내가 쓰는 제품을 골라 주세요.");
  try {
    const plan = await api("POST", "/api/plan", { productIds: [...S.picked], skinType: S.skinType });
    if (ticket !== latest) return;
    renderWarnings(plan);
    renderWeek(plan);
    renderUsage(plan);
    $("disclaimer").textContent = plan.disclaimer;
  } catch (error) {
    if (ticket === latest) renderEmpty(`계획을 만들지 못했습니다: ${error.message}`);
  }
}

async function start() {
  const [types, products] = await Promise.all([api("GET", "/api/skin-types"), api("GET", "/api/products")]);
  S.products = products.products;
  restore();
  renderSkinTypes(types.skinTypes);
  renderProducts();
  refresh();
}

start().catch((error) => renderEmpty(`서버에 연결하지 못했습니다: ${error.message}`));
