// 필요 성분(모달): 내 피부에서 고른 고민에 필요한 성분을 DB의 성분 가운데서 고른다. 성분마다 "...에 좋아요" 설명이 붙는다.
// 고른 성분은 루틴 만들기에서 제품을 추천할 때 쓴다.
import { groupIngredients, ingredientBlurb } from "./labels.js";
function IngredientCard({ ingredient, on, myConcerns, onToggle }) {
  const { title, detail } = ingredientBlurb(ingredient, myConcerns);
  return (
    <button type="button" className={`need-card${on ? " on" : ""}`} aria-pressed={on} onClick={() => onToggle(ingredient.name)}>
      <span className="need-name">{ingredient.name}{ingredient.active && <i className="need-active">활성</i>}</span>
      <span className="need-title">{title}</span>
      {detail && <span className="muted small">{detail}</span>}
    </button>
  );
}
export default function RoutineNeeds({ concerns, myConcerns, ingredients, error, picked, onToggleIngredient, onPickRelated, onClear, onOpenSkin }) {
  const { related, others } = groupIngredients(ingredients, myConcerns);
  const names = concerns.filter((c) => myConcerns.includes(c.code)).map((c) => c.name);
  const card = (i) => (
    <IngredientCard key={i.name} ingredient={i} on={picked.includes(i.name)} myConcerns={myConcerns} onToggle={onToggleIngredient} />
  );
  return (
    <div className="panel">
      {error && <p className="notice avoid">성분을 불러오지 못했어요: {error}</p>}
      {myConcerns.length === 0 ? (
        <div className="notice info">
          <b>피부 고민을 먼저 골라 주세요</b>
          <div>고민을 고르면 그 고민에 필요한 성분이 먼저 보여요. 아래에서 다른 성분을 직접 고를 수도 있어요.</div>
          <button type="button" className="small" onClick={onOpenSkin}>내 피부에서 고민 고르기</button>
        </div>
      ) : (
        <p className="muted small">고른 고민: <b>{names.join(", ")}</b> · 성분 {picked.length}개를 골랐어요</p>
      )}
      {related.length > 0 && (
        <>
          <div className="panel-head">
            <h3 className="first">고민에 필요한 성분</h3>
            <span className="head-actions">
              <button type="button" className="small" onClick={() => onPickRelated(related.map((i) => i.name))}>모두 고르기</button>
              {picked.length > 0 && <button type="button" className="small" onClick={onClear}>선택 지우기</button>}
            </span>
          </div>
          <div className="need-grid">{related.map(card)}</div>
        </>
      )}
      {others.length > 0 && (
        <details className="need-more" open={related.length === 0}>
          <summary>{related.length ? "그 밖의 성분 보기" : "성분 고르기"} <span className="muted small">{others.length}개</span></summary>
          <div className="need-grid">{others.map(card)}</div>
        </details>
      )}
    </div>
  );
}
