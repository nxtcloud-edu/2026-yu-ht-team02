// 루틴 만들기(모달): ① 세안부터 단계별 제품 → ② 같이 쓰면 안 되는 조합 → ③ 한 주 사용법.
// 고른 제품이 곧 한 주 보드의 기준이다(내 화장품을 따로 넣지 않는다). 피부 고민과 필요한 성분은 앞의 두 모달에서 고른다.
// 제품을 하나 이상 고르거나 성분을 고르면 서버(/api/routine/suggest)에 물어 비어 있는 단계의 추천과 주의 조합을 받는다.
import { useEffect, useRef, useState } from "react";
import { api } from "./api.js";
import { applyRecommendation, toggleChoice } from "./labels.js";
import RoutineSteps from "./RoutineSteps.jsx";
import RoutineWarnings from "./RoutineWarnings.jsx";
import WeekGuide from "./WeekGuide.jsx";
const DEBOUNCE_MS = 700;   // 연달아 고르는 동안은 기다렸다가 한 번만 묻는다
export default function RoutineSection({ catalog, skinType, concerns, routine, plan, planError, onRoutine, onRegistered }) {
  const [suggestion, setSuggestion] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const { ingredients: picked, steps } = routine;
  const overrides = routine.overrides || {};
  const chosenCount = Object.keys(steps).length;
  const ask = chosenCount > 0 || picked.length > 0;
  // 입력이 바뀌면 잠시 뒤 다시 묻는다. 늦게 온 옛 응답은 버린다.
  // 제품마다 정한 때·요일(overrides)은 한 주 보드에만 쓰이고 추천 계산에는 쓰이지 않으므로 키에 넣지 않는다(눌러도 AI를 다시 부르지 않는다).
  const key = JSON.stringify([skinType, concerns, picked, steps]);
  const latest = useRef(0);
  useEffect(() => {
    const ticket = ++latest.current;
    if (!ask) {
      setSuggestion(null);
      setError("");
      setLoading(false);
      return;
    }
    setLoading(true);
    const timer = setTimeout(() => {
      api("POST", "/api/routine/suggest", { skinType, concerns, ingredients: picked, steps })
        .then((result) => { if (ticket === latest.current) { setSuggestion(result); setError(""); } })
        .catch((e) => { if (ticket === latest.current) { setSuggestion(null); setError(e.message); } })
        .finally(() => { if (ticket === latest.current) setLoading(false); });
    }, DEBOUNCE_MS);
    return () => clearTimeout(timer);
  }, [key]);
  // 제품의 때·요일 지정: 칸 켜고 끄기(toggle), 추천 적용(apply), 자동으로 되돌리기(clear)
  const setUsage = (productId, action, a, b) => {
    let next = overrides;
    if (action === "toggle") next = toggleChoice(overrides, productId, a, b);
    else if (action === "apply") next = applyRecommendation(overrides, a);
    else { next = { ...overrides }; delete next[productId]; }
    onRoutine({ ...routine, overrides: next });
  };
  const setStep = (code, id) => {
    const next = { ...steps };
    if (id == null) delete next[code]; else next[code] = id;
    setNotice("");
    onRoutine({ ...routine, steps: next });
  };
  // 직접 등록한 제품(또는 이미 있던 제품)을 그 단계에 넣는다.
  const registered = (code, product, unknown, existingId) => {
    if (product) onRegistered(product);
    setStep(code, product ? product.id : existingId);
    setNotice(product
      ? (unknown.length ? `등록했어요. DB에 없는 성분 ${unknown.length}개(${unknown.join(", ")})는 효과를 모르는 성분으로 둬요.` : "등록했어요.")
      : "이미 있는 제품이라 새로 만들지 않고 그 제품을 넣었어요.");
  };
  return (
    <div className="panel">
      <p className="muted small">세안부터 한 단계씩 제품을 넣어 보세요. 하나를 고르면 비어 있는 단계에 어울리는 제품을 추천해요. 고른 제품은 한 주 보드에 바로 반영돼요.</p>
      {notice && <p className="notice ok" role="status">{notice}</p>}
      <h3 className="first">① 단계별 제품</h3>
      <RoutineSteps products={catalog.products} steps={steps} overrides={overrides} onUsage={setUsage} onSet={setStep} onRegistered={registered}
        suggestion={suggestion} loading={loading} />
      <RoutineWarnings warnings={suggestion?.warnings || []} products={catalog.products} suggestion={suggestion}
        loading={loading} error={error} />
      <WeekGuide plan={plan} error={planError} />
    </div>
  );
}
