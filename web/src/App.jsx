// Skinary 화면. 한 화면 안에 왼쪽 메뉴 버튼, 위 머리글, 가운데 한 주 루틴 보드가 있다.
// 메뉴 버튼(내 피부, 내 화장품, 성분, 주의 조합, 추천)과 보드 칸은 팝업을 연다. 화면 전체는 스크롤하지 않고 보드만 좌우·상하로 스크롤한다.
// 흐름: 피부 타입·고민·제품 목록을 읽는다 → 사용자가 고른다 → /api/plan으로 루틴, /api/recommendations로 추천을 받는다.
// 고른 값은 이 브라우저(localStorage)에 남긴다.
import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api.js";
import DayDetail from "./DayDetail.jsx";
import IngredientsSection from "./IngredientsSection.jsx";
import Popup from "./Popup.jsx";
import { ProductNames } from "./ProductNames.jsx";
import ProductsSection from "./ProductsSection.jsx";
import RecommendSection from "./RecommendSection.jsx";
import RoutineSection from "./RoutineSection.jsx";
import RulesSection from "./RulesSection.jsx";
import Sidebar, { PANELS } from "./Sidebar.jsx";
import SkinSection from "./SkinSection.jsx";
import StageHead from "./StageHead.jsx";
import WeekBoard from "./WeekBoard.jsx";
import { DAY_NAMES, DEFAULT_DISCLAIMER, SLOT_NAMES, cleanSteps, slideIndex, stepSlide } from "./labels.js";

const SAVED = "skinary.v2";
const NO_PRODUCTS = [];   // 목록을 받기 전에도 같은 배열을 넘겨 이름 표가 다시 만들어지지 않게 한다
const DAY_CODES = ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"];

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
    // 루틴 만들기: 고른 성분 이름과 단계별 제품(지금 DB의 제품이고 단계가 맞는 것만)
    routine: { ingredients: (saved.routine?.ingredients || []).filter((n) => typeof n === "string").slice(0, 20),
               steps: cleanSteps(saved.routine?.steps, products) },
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
  const [today] = useState(() => now().day);
  const [focus, setFocus] = useState(now);           // 보드 가운데 온 요일과 보고 있는 때
  const [panel, setPanel] = useState(null);          // 열린 메뉴 팝업(PANELS의 key)
  const [detail, setDetail] = useState(null);        // 열린 칸 팝업 {day, slot}
  const board = useRef(null);
  const target = useRef(null);   // 화살표로 마지막에 가려던 열 {day, slot}. 도착하거나 직접 스크롤하면 비운다.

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

  // 처음에는 오늘 요일을 보드 가운데에 둔다.
  const start = useRef(focus);   // 처음 보여 줄 열: 오늘, 지금이 아침이면 아침 열 저녁이면 저녁 열
  useEffect(() => { board.current?.scrollToSlide(slideIndex(start.current), false); }, []);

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
  const addOwned = (ids) => setChoice((c) => ({ ...c, owned: [...new Set([...c.owned, ...ids])] }));
  const toggleConcern = (code) => setChoice((c) => ({
    ...c, concerns: c.concerns.includes(code) ? c.concerns.filter((x) => x !== code) : [...c.concerns, code] }));
  // 주의 조합 팝업의 "장벽 제품 추천 보기"는 그 고민을 고르고 추천 팝업으로 바꿔 연다.
  const showConcern = (code) => {
    setChoice((c) => (c.concerns.includes(code) ? c : { ...c, concerns: [...c.concerns, code] }));
    setPanel("recommend");
  };
  const addRegistered = (product) => {
    setCatalog((c) => ({ ...c, products: [...c.products, product] }));
    setOwned(product.id, true);
  };
  const onUserScroll = useCallback(() => { target.current = null; }, []);
  const onFocus = useCallback((next) => {
    setFocus(next);
    const t = target.current;
    if (t && t.day === next.day && t.slot === next.slot) target.current = null;   // 목표에 도착
  }, []);
  // 요일과 때(아침·저녁)를 골라 그 열을 보드 가운데로 옮긴다. 때를 안 주면 보고 있는 때 그대로 요일만 옮긴다.
  // 머리글은 보드가 스크롤되며 가운데에 오는 열을 따라 바뀐다.
  // 화살표를 빠르게 연달아 눌러도 한 칸씩 가도록, 마지막으로 가려던 열(target)을 기억해 그 열 기준으로 넘긴다.
  // 목표 열에 도착하면 target을 비운다. 사용자가 보드를 직접 스크롤하면(onUserScroll) 그 위치를 새 기준으로 삼는다.
  const goTo = (next) => {
    target.current = next;
    board.current?.scrollToSlide(slideIndex(next));
  };
  const pickSlide = (day, slot = focus.slot) => goTo({ day, slot });
  const stepSlideBy = (delta) => goTo(stepSlide(target.current || focus, delta));
  const owned = catalog && choice ? catalog.products.filter((p) => choice.owned.includes(p.id)) : [];
  const counts = {
    products: owned.length,
    rules: plan ? plan.conflicts.length + plan.warnings.length : 0,
    recommend: choice?.concerns.length || 0,
    routine: Object.keys(choice?.routine?.steps || {}).length,
  };
  const current = PANELS.find((p) => p.key === panel);

  function panelBody(key) {
    if (!catalog || !choice) return <p className="muted">목록을 불러오는 중입니다.</p>;
    if (key === "skin") {
      return <SkinSection skinTypes={catalog.skinTypes} concerns={catalog.concerns} skinType={choice.skinType}
        myConcerns={choice.concerns} onSkinType={(skinType) => update({ skinType })} onToggleConcern={toggleConcern} />;
    }
    if (key === "products") {
      return <ProductsSection products={catalog.products} owned={choice.owned} onOwned={setOwned}
        onRegistered={addRegistered} />;
    }
    if (key === "ingredients") return <IngredientsSection products={owned} />;
    if (key === "rules") return <RulesSection plan={plan} error={planError} onShowConcern={showConcern} />;
    if (key === "routine") {
      return <RoutineSection catalog={catalog} skinType={choice.skinType} concerns={choice.concerns} routine={choice.routine}
        onToggleConcern={toggleConcern} onRoutine={(routine) => update({ routine })} onAddOwned={addOwned} />;
    }
    return <RecommendSection recs={recs} error={recsError} sorts={catalog.sorts} sort={choice.sort}
      onSort={(sort) => update({ sort })} hasConcerns={choice.concerns.length > 0} owned={choice.owned}
      skinType={choice.skinType} onOwned={setOwned} />;
  }

  return (
    <ProductNames products={catalog?.products || NO_PRODUCTS}>
    <div className="app" data-slot={focus.slot}>
      <Sidebar current={panel} counts={counts} onOpen={setPanel} />
      <main className="stage">
        <StageHead plan={plan} focus={focus} today={today} ownedCount={owned.length} onPick={pickSlide} onStep={stepSlideBy} />
        {loadError && <p className="notice avoid">서버에 연결하지 못했습니다: {loadError}</p>}
        {planError && <p className="notice avoid">루틴을 만들지 못했습니다: {planError}</p>}
        <div className="board-wrap">
          <span className="watermark" key={focus.day} aria-hidden="true">{DAY_CODES[focus.day]}</span>
          <WeekBoard ref={board} plan={plan} today={today} focusDay={focus.day} focusSlot={focus.slot}
            onFocus={onFocus} onUserScroll={onUserScroll} onOpen={setDetail} />
        </div>
        <p className="disclaimer">{plan?.disclaimer || DEFAULT_DISCLAIMER}</p>
      </main>

      <Popup title={current?.title || ""} open={Boolean(current)} wide={current?.wide} side
        onClose={() => setPanel(null)}>
        {/* 팝업이 열린 동안 뒤의 메뉴는 누를 수 없으므로, 팝업 안에서 다른 메뉴로 바로 바꾼다. */}
        <div className="popup-tabs" role="tablist" aria-label="메뉴 바꾸기">
          {PANELS.map((p) => (
            <button key={p.key} type="button" role="tab" aria-selected={p.key === panel}
              className={`tab${p.key === panel ? " on" : ""}`} onClick={() => setPanel(p.key)}>
              {p.label}{counts[p.key] > 0 && <i>{counts[p.key]}</i>}
            </button>
          ))}
        </div>
        {current && panelBody(current.key)}
      </Popup>
      <Popup title={detail ? `${DAY_NAMES[detail.day]} ${SLOT_NAMES[detail.slot]}` : ""} open={Boolean(detail)}
        onClose={() => setDetail(null)}>
        {detail && <DayDetail plan={plan} selected={detail} />}
      </Popup>
    </div>
    </ProductNames>
  );
}
