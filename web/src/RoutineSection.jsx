// 루틴 만들기(팝업): ① 피부 고민 → ② 필요한 성분 → ③ 세안부터 단계별 제품 → ④ 위험한 조합.
// 제품을 하나 이상 고르거나 성분을 고르면 서버(/api/routine/suggest)에 물어 비어 있는 단계의 추천과 주의 조합을 받는다.
import { useEffect, useRef, useState } from "react";
import { api } from "./api.js";
import RoutineNeeds from "./RoutineNeeds.jsx";
import RoutineSteps from "./RoutineSteps.jsx";
import RoutineWarnings from "./RoutineWarnings.jsx";
const DEBOUNCE_MS = 700;   // 연달아 고르는 동안은 기다렸다가 한 번만 묻는다
export default function RoutineSection({ catalog, skinType, concerns, routine, onToggleConcern, onRoutine, onAddOwned }) {
  const [ingredients, setIngredients] = useState([]);
  const [ingredientError, setIngredientError] = useState("");
  const [suggestion, setSuggestion] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [added, setAdded] = useState(false);
  const { ingredients: picked, steps } = routine;
  const chosenIds = Object.values(steps);
  const ask = chosenIds.length > 0 || picked.length > 0;
  useEffect(() => {
    api("GET", "/api/ingredients").then((r) => setIngredients(r.ingredients)).catch((e) => setIngredientError(e.message));
  }, []);
  // 입력이 바뀌면 잠시 뒤 다시 묻는다. 늦게 온 옛 응답은 버린다.
  const key = JSON.stringify([skinType, concerns, picked, steps]);
  const latest = useRef(0);
  useEffect(() => {
    const ticket = ++latest.current;
    setAdded(false);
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
  const toggleIngredient = (name) =>
    onRoutine({ ...routine, ingredients: picked.includes(name) ? picked.filter((n) => n !== name) : [...picked, name] });
  const pickRelated = (names) => onRoutine({ ...routine, ingredients: [...new Set([...picked, ...names])] });
  const setStep = (code, id) => {
    const next = { ...steps };
    if (id == null) delete next[code]; else next[code] = id;
    onRoutine({ ...routine, steps: next });
  };
  const addAll = () => { onAddOwned(chosenIds); setAdded(true); };
  return (
    <div className="panel">
      <p className="muted small">고민과 성분을 고르고, 세안부터 한 단계씩 제품을 넣어 보세요. 하나를 고르면 비어 있는 단계에 어울리는 제품을 추천해요.</p>
      <RoutineNeeds concerns={catalog.concerns} myConcerns={concerns} onToggleConcern={onToggleConcern}
        ingredients={ingredients} picked={picked} onToggleIngredient={toggleIngredient} onPickRelated={pickRelated} />
      {ingredientError && <p className="notice avoid">성분을 불러오지 못했어요: {ingredientError}</p>}
      <h3>③ 단계별 제품 <span className="muted small">세안 → 토너 → 세럼 → 트리트먼트 → 보습 → 자외선 차단</span></h3>
      <RoutineSteps products={catalog.products} steps={steps} onSet={setStep} suggestion={suggestion} loading={loading} />
      <RoutineWarnings warnings={suggestion?.warnings || []} products={catalog.products} suggestion={suggestion}
        loading={loading} error={error} />
      {chosenIds.length > 0 && (
        <div className="route-foot">
          <button type="button" onClick={addAll} disabled={added}>{added ? "내 화장품에 넣었어요" : `고른 제품 ${chosenIds.length}개를 내 화장품에 넣기`}</button>
          <span className="muted small">넣으면 한 주 보드에 아침·저녁 루틴으로 반영돼요.</span>
        </div>
      )}
    </div>
  );
}
