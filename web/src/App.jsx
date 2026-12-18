// Skinary 화면. 한 화면 안에 왼쪽 메뉴 버튼, 위 머리글, 가운데 한 주 루틴 보드가 있다.
// 메뉴 버튼 세 개(내 피부, 필요 성분, 루틴 만들기)는 각각 따로 모달을 열고, 보드 칸은 그때의 자세한 루틴을 연다.
// 흐름: 내 피부(타입·고민) → 필요 성분 → 루틴 만들기(세안부터 단계별 제품). 고른 단계별 제품이 곧 한 주 보드의 기준이다.
// 화면 전체는 스크롤하지 않고 보드만 좌우로(칸이 길면 위아래로도) 스크롤한다. 고른 값은 이 브라우저(localStorage)에 남긴다.
import { Suspense, lazy, useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api.js";
import DayDetail from "./DayDetail.jsx";
import Popup from "./Popup.jsx";
import { ProductNames } from "./ProductNames.jsx";
import ModalNav from "./ModalNav.jsx";
import RoutineNeeds from "./RoutineNeeds.jsx";
import RoutineSection from "./RoutineSection.jsx";
import Sidebar, { PANELS } from "./Sidebar.jsx";
import SkinSection from "./SkinSection.jsx";
import StageHead from "./StageHead.jsx";
import WeekBoard, { slotOf } from "./WeekBoard.jsx";
import { DAY_NAMES, DEFAULT_DISCLAIMER, SLOT_NAMES, cleanOverrides, cleanSteps, migrateOwned, overridesForServer, slideIndex, stepSlide } from "./labels.js";

const Vanity3D = lazy(() => import("./Vanity3D.jsx"));   // three.js는 무거워서 화면이 뜬 뒤에 받는다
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
// 예전 화면은 "내 화장품"을 따로 저장했다(owned). 단계별 제품이 아직 없으면 그것을 종류별로 한 개씩 옮겨 보드가 비지 않게 한다.
function cleanChoice(saved, { skinTypes, concerns, products }) {
  const concernCodes = new Set(concerns.map((c) => c.code));
  let steps = cleanSteps(saved.routine?.steps, products);
  if (!Object.keys(steps).length && saved.owned) steps = migrateOwned(saved.owned, products);
  return {
    skinType: skinTypes.some((t) => t.code === saved.skinType) ? saved.skinType : skinTypes[0].code,
    concerns: (saved.concerns || []).filter((c) => concernCodes.has(c)),
    // 루틴 만들기: 고른 성분 이름과 단계별 제품(지금 DB의 제품이고 단계가 맞는 것만)
    routine: { ingredients: (saved.routine?.ingredients || []).filter((n) => typeof n === "string").slice(0, 20),
               steps,
               // 제품마다 사용자가 정한 때와 요일. 지금 고른 제품의 것만 남긴다.
               overrides: cleanOverrides(saved.routine?.overrides, steps) },
  };
}
function now() {
  const date = new Date();
  return { day: (date.getDay() + 6) % 7, slot: date.getHours() < 15 ? "AM" : "PM" };
}

export default function App() {
  const [catalog, setCatalog] = useState(null);      // {skinTypes, concerns, products}
  const [loadError, setLoadError] = useState("");
  const [choice, setChoice] = useState(null);        // {skinType, concerns, routine: {ingredients, steps}}
  const [plan, setPlan] = useState(null);
  const [planError, setPlanError] = useState("");
  const [today] = useState(() => now().day);
  const [focus, setFocus] = useState(now);           // 보드 가운데 온 요일과 보고 있는 때
  const [panel, setPanel] = useState(null);          // 열린 모달(PANELS의 key). 한 번에 하나만 열린다
  const [detail, setDetail] = useState(null);        // 열린 칸 팝업 {day, slot}
  const [ingredients, setIngredients] = useState([]);    // DB의 성분(필요 성분 모달에서 고른다)
  const [ingredientError, setIngredientError] = useState("");
  const board = useRef(null);
  const target = useRef(null);   // 화살표로 마지막에 가려던 열 {day, slot}. 도착하거나 직접 스크롤하면 비운다.

  useEffect(() => {
    Promise.all([api("GET", "/api/skin-types"), api("GET", "/api/concerns"), api("GET", "/api/products")])
      .then(([types, concerns, products]) => {
        const loaded = { skinTypes: types.skinTypes, concerns: concerns.concerns, products: products.products };
        setCatalog(loaded);
        setChoice(cleanChoice(loadSaved(), loaded));
      })
      .catch((error) => setLoadError(error.message));
    api("GET", "/api/ingredients").then((r) => setIngredients(r.ingredients)).catch((e) => setIngredientError(e.message));
  }, []);

  // 처음에는 오늘 요일을 보드 가운데에 둔다.
  const start = useRef(focus);   // 처음 보여 줄 열: 오늘, 지금이 아침이면 아침 열 저녁이면 저녁 열
  useEffect(() => { board.current?.scrollToSlide(slideIndex(start.current), false); }, []);

  useEffect(() => {
    if (choice) localStorage.setItem(SAVED, JSON.stringify(choice));
  }, [choice]);

  // 고른 제품이나 피부 타입이 바뀌면 한 주 루틴을 다시 받는다. 늦게 온 옛 응답은 버린다.
  const stepIds = choice ? Object.values(choice.routine.steps) : [];
  const sent = choice ? overridesForServer(choice.routine.overrides) : {};
  const stepKey = JSON.stringify([stepIds, sent]);
  useEffect(() => {
    if (!choice) return;
    if (!stepIds.length) {
      setPlan(null);
      setPlanError("");
      return;
    }
    let current = true;
    api("POST", "/api/plan", { productIds: stepIds, skinType: choice.skinType, overrides: sent })
      .then((result) => { if (current) { setPlan(result); setPlanError(""); } })
      .catch((error) => { if (current) { setPlan(null); setPlanError(error.message); } });
    return () => { current = false; };
  }, [stepKey, choice?.skinType]);
  const update = (fields) => setChoice((c) => ({ ...c, ...fields }));
  const toggleConcern = (code) => setChoice((c) => ({
    ...c, concerns: c.concerns.includes(code) ? c.concerns.filter((x) => x !== code) : [...c.concerns, code] }));
  // 단계의 제품을 빼거나 바꾸면 그 제품에 정해 둔 때·요일도 함께 지운다(서버가 고르지 않은 제품의 지정을 거절한다).
  const setRoutine = (routine) => update({ routine: { ...routine, overrides: cleanOverrides(routine.overrides, routine.steps) } });
  const toggleIngredient = (name) => setChoice((c) => {
    const have = c.routine.ingredients;
    return { ...c, routine: { ...c.routine, ingredients: have.includes(name) ? have.filter((n) => n !== name) : [...have, name] } };
  });
  const pickIngredients = (names) => setChoice((c) => ({
    ...c, routine: { ...c.routine, ingredients: [...new Set([...c.routine.ingredients, ...names])] } }));
  const clearIngredients = () => setChoice((c) => ({ ...c, routine: { ...c.routine, ingredients: [] } }));
  // 직접 등록한 제품은 목록에 보태서 그 단계에서 고를 수 있게 한다.
  const addRegistered = (product) => setCatalog((c) => ({ ...c, products: [...c.products, product] }));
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
  const chosen = catalog && choice ? catalog.products.filter((p) => stepIds.includes(p.id)) : [];
  const counts = {
    skin: choice?.concerns.length || 0,
    needs: choice?.routine.ingredients.length || 0,
    routine: stepIds.length,
  };
  const idx = PANELS.findIndex((p) => p.key === panel);
  // 모달은 따로 열린다. 이동 버튼은 지금 모달을 닫고 앞뒤 모달을 연다.
  const nav = { prev: PANELS[idx - 1], next: PANELS[idx + 1], onGo: setPanel, onClose: () => setPanel(null) };
  const nothing = !catalog || !choice;
  const skinBody = nothing ? null : (
    <>
      <SkinSection skinTypes={catalog.skinTypes} concerns={catalog.concerns} skinType={choice.skinType}
        myConcerns={choice.concerns} onSkinType={(skinType) => update({ skinType })} onToggleConcern={toggleConcern} />
      <ModalNav {...nav} />
    </>
  );
  const needsBody = nothing ? null : (
    <>
      <RoutineNeeds concerns={catalog.concerns} myConcerns={choice.concerns} ingredients={ingredients} error={ingredientError}
        picked={choice.routine.ingredients} onToggleIngredient={toggleIngredient} onPickRelated={pickIngredients}
        onClear={clearIngredients} onOpenSkin={() => setPanel("skin")} />
      <ModalNav {...nav} />
    </>
  );
  const routineBody = nothing ? null : (
    <>
      <RoutineSection catalog={catalog} skinType={choice.skinType} concerns={choice.concerns} routine={choice.routine}
        plan={plan} planError={planError} onRoutine={setRoutine} onRegistered={addRegistered} />
      <ModalNav {...nav} done="완료" />
    </>
  );
  const bodies = { skin: skinBody, needs: needsBody, routine: routineBody };
  return (
    <ProductNames products={catalog?.products || NO_PRODUCTS}>
    <div className="app" data-slot={focus.slot}>
      <Sidebar current={panel} counts={counts} onOpen={setPanel} />
      <main className="stage">
        <StageHead plan={plan} focus={focus} today={today} ownedCount={chosen.length} onPick={pickSlide} onStep={stepSlideBy}>
          {/* 가운데 와 있는 때의 루틴 제품을 큰 요일 글씨 옆 빈 곳에 화장대 위 3D로 올려 둔다 */}
          <Suspense fallback={<div className="vanity" />}>
            <Vanity3D steps={slotOf(plan, focus.day, focus.slot).steps} products={catalog?.products || NO_PRODUCTS}
              night={focus.slot === "PM"} hasPlan={Boolean(plan)} />
          </Suspense>
        </StageHead>
        {loadError && <p className="notice avoid">서버에 연결하지 못했습니다: {loadError}</p>}
        {planError && <p className="notice avoid">루틴을 만들지 못했습니다: {planError}</p>}
        <div className="board-wrap">
          <span className="watermark" key={focus.day} aria-hidden="true">{DAY_CODES[focus.day]}</span>
          <WeekBoard ref={board} plan={plan} today={today} focusDay={focus.day} focusSlot={focus.slot}
            onFocus={onFocus} onUserScroll={onUserScroll} onOpen={setDetail} />
        </div>
        <p className="disclaimer">{plan?.disclaimer || DEFAULT_DISCLAIMER}</p>
      </main>

      {/* 세 모달은 서로 독립이다. 한 번에 하나만 열리고 탭으로 오가지 않는다. */}
      {PANELS.map((p) => (
        <Popup key={p.key} title={p.title} open={panel === p.key} wide={p.wide} onClose={() => setPanel((now) => (now === p.key ? null : now))}>
          {bodies[p.key]}
        </Popup>
      ))}
      <Popup title={detail ? `${DAY_NAMES[detail.day]} ${SLOT_NAMES[detail.slot]}` : ""} open={Boolean(detail)}
        onClose={() => setDetail(null)}>
        {detail && <DayDetail plan={plan} selected={detail} />}
      </Popup>
    </div>
    </ProductNames>
  );
}
