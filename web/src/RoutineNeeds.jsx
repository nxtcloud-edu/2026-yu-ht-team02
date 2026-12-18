// 루틴 만들기 ①②: 피부 고민을 고르고, 필요한 성분을 DB의 성분 가운데서 고른다. 성분마다 "...에 좋아요" 설명이 붙는다.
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
export default function RoutineNeeds({ concerns, myConcerns, onToggleConcern, ingredients, picked, onToggleIngredient, onPickRelated }) {
  const { related, others } = groupIngredients(ingredients, myConcerns);
  const card = (i) => (
    <IngredientCard key={i.name} ingredient={i} on={picked.includes(i.name)} myConcerns={myConcerns} onToggle={onToggleIngredient} />
  );
  return (
    <>
      <h3 className="first">① 피부 고민 <span className="muted small">여러 개 고를 수 있어요</span></h3>
      <div className="pills" role="group" aria-label="피부 고민">
        {concerns.map((c) => (
          <button key={c.code} type="button" className={`pill${myConcerns.includes(c.code) ? " on" : ""}`}
            aria-pressed={myConcerns.includes(c.code)} onClick={() => onToggleConcern(c.code)}>{c.name}</button>
        ))}
      </div>
      <h3>② 필요한 성분 <span className="muted small">{picked.length}개 골랐어요</span></h3>
      {myConcerns.length === 0 && <p className="muted small">고민을 고르면 그 고민에 필요한 성분이 먼저 보여요. 아래에서 다른 성분도 고를 수 있어요.</p>}
      {related.length > 0 && (
        <>
          <div className="panel-head">
            <span className="muted small">고른 고민에 필요한 성분</span>
            <button type="button" className="small" onClick={() => onPickRelated(related.map((i) => i.name))}>모두 고르기</button>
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
    </>
  );
}
