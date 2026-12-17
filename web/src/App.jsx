// Skinary 화면. 위는 한 주 아침·저녁 루틴 달력, 아래는 1 내 피부 → 2 내 화장품 → 3 성분과 효과
// → 4 주의 조합과 회복 → 5 고민별 추천이다.
// 흐름: 피부 타입·고민·제품 목록을 읽는다 → 사용자가 고른다 → /api/plan으로 루틴, /api/recommendations로 추천을 받는다.
// 고른 값은 이 브라우저(localStorage)에 남긴다.
import { useEffect, useState } from "react";
import { api } from "./api.js";
import Calendar from "./Calendar.jsx";
import DayDetail from "./DayDetail.jsx";
import IngredientsSection from "./IngredientsSection.jsx";
import ProductsSection from "./ProductsSection.jsx";
import RecommendSection from "./RecommendSection.jsx";
import RulesSection from "./RulesSection.jsx";
import SkinSection from "./SkinSection.jsx";
import { DEFAULT_DISCLAIMER } from "./labels.js";

const SAVED = "skinary.v2";

function loadSaved() {
  try {
    return JSON.parse(localStorage.getItem(SAVED) || "{}");
  } catch {
    return {};
  }
}

// 저장해 둔 선택 가운데 지금 DB에도 있는 것만 남긴다.
function cleanChoice(saved, { skinTypes, concerns, sorts, products }) {
  const productIds = new Set(products.map((p) => p.id));
  const concernCodes = new Set(concerns.map((c) => c.code));
  return {
    skinType: skinTypes.some((t) => t.code === saved.skinType) ? saved.skinType : skinTypes[0].code,
    concerns: (saved.concerns || []).filter((c) => concernCodes.has(c)),
    owned: (saved.owned || []).filter((id) => productIds.has(id)),
    sort: sorts.some((s) => s.code === saved.sort) ? saved.sort : sorts[0].code,
  };
}

function now() {
  const date = new Date();
  return { day: (date.getDay() + 6) % 7, slot: date.getHours() < 15 ? "AM" : "PM" };
}

export default function App() {
  const [catalog, setCatalog] = useState(null);      // {skinTypes, concerns, sorts, products}
  const [loadError, setLoadError] = useState("");
  const [choice, setChoice] = useState(null);        // {skinType, concerns, owned, sort}
  const [plan, setPlan] = useState(null);
  const [planError, setPlanError] = useState("");
  const [recs, setRecs] = useState(null);
  const [recsError, setRecsError] = useState("");
  const [selected, setSelected] = useState(now);

  useEffect(() => {
    Promise.all([api("GET", "/api/skin-types"), api("GET", "/api/concerns"), api("GET", "/api/products")])
      .then(([types, concerns, products]) => {
        const loaded = { skinTypes: types.skinTypes, concerns: concerns.concerns, sorts: concerns.sorts,
                         products: products.products };
        setCatalog(loaded);
        setChoice(cleanChoice(loadSaved(), loaded));
      })
      .catch((error) => setLoadError(error.message));
  }, []);

  useEffect(() => {
    if (choice) localStorage.setItem(SAVED, JSON.stringify(choice));
  }, [choice]);

  // 고른 제품이나 피부 타입이 바뀌면 루틴을 다시 받는다. 늦게 온 옛 응답은 버린다.
  useEffect(() => {
    if (!choice) return;
    if (!choice.owned.length) {
      setPlan(null);
      setPlanError("");
      return;
    }
    let current = true;
    api("POST", "/api/plan", { productIds: choice.owned, skinType: choice.skinType })
      .then((result) => { if (current) { setPlan(result); setPlanError(""); } })
      .catch((error) => { if (current) { setPlan(null); setPlanError(error.message); } });
    return () => { current = false; };
  }, [choice?.owned, choice?.skinType]);

  useEffect(() => {
    if (!choice) return;
    if (!choice.concerns.length) {
      setRecs(null);
      setRecsError("");
      return;
    }
    let current = true;
    const query = new URLSearchParams({ concerns: choice.concerns.join(","), sort: choice.sort });
    api("GET", `/api/recommendations?${query}`)
      .then((result) => { if (current) { setRecs(result); setRecsError(""); } })
      .catch((error) => { if (current) { setRecs(null); setRecsError(error.message); } });
    return () => { current = false; };
  }, [choice?.concerns, choice?.sort]);

  const update = (fields) => setChoice((c) => ({ ...c, ...fields }));
  const setOwned = (id, on) => setChoice((c) => ({
    ...c, owned: on ? [...new Set([...c.owned, id])] : c.owned.filter((x) => x !== id) }));
  const toggleConcern = (code) => setChoice((c) => ({
    ...c, concerns: c.concerns.includes(code) ? c.concerns.filter((x) => x !== code) : [...c.concerns, code] }));
  const showConcern = (code) => {
    setChoice((c) => (c.concerns.includes(code) ? c : { ...c, concerns: [...c.concerns, code] }));
    document.getElementById("recommend")?.scrollIntoView({ behavior: "smooth" });
  };
  const addRegistered = (product) => {
    setCatalog((c) => ({ ...c, products: [...c.products, product] }));
    setOwned(product.id, true);
  };

  return (
    <>
      <header className="hero">
        <h1>skin ary.</h1>
        <p className="sub">SKIN · ROUTINE · CALENDAR</p>
        <Calendar plan={plan} selected={selected} onSelect={setSelected} />
        <p className="tagline">매일의 루틴이 만드는 피부의 변화.</p>
        <ul className="legend">
          <li><i className="swatch sun active" /><i className="swatch moon active" />활성 성분을 쓰는 때</li>
          <li><i className="swatch sun" /><i className="swatch moon" />기본 루틴</li>
          <li><span className="caption recovery">회복</span>성분을 쉬는 밤</li>
        </ul>
      </header>

      <main className="page">
        {loadError && <p className="notice avoid">서버에 연결하지 못했습니다: {loadError}</p>}
        <DayDetail plan={plan} selected={selected} />
        {catalog && choice && (
          <>
            <SkinSection skinTypes={catalog.skinTypes} concerns={catalog.concerns} skinType={choice.skinType}
              myConcerns={choice.concerns} onSkinType={(skinType) => update({ skinType })} onToggleConcern={toggleConcern} />
            <ProductsSection products={catalog.products} owned={choice.owned} onOwned={setOwned}
              onRegistered={addRegistered} />
            <IngredientsSection products={catalog.products.filter((p) => choice.owned.includes(p.id))} />
            <RulesSection plan={plan} error={planError} onShowConcern={showConcern} />
            <RecommendSection recs={recs} error={recsError} sorts={catalog.sorts} sort={choice.sort}
              onSort={(sort) => update({ sort })} hasConcerns={choice.concerns.length > 0} owned={choice.owned}
              skinType={choice.skinType} onOwned={setOwned} />
          </>
        )}
        <p className="disclaimer">{plan?.disclaimer || DEFAULT_DISCLAIMER}</p>
      </main>
    </>
  );
}
