// 성분과 효과(팝업): 내 화장품 전체가 하는 일(효과별 제품 수)과 제품마다 활성 성분 함량, 효과, 전성분.
import { CATEGORIES, UNKNOWN_FAMILY, effectsOf, percentText, productLabel } from "./labels.js";

export default function IngredientsSection({ products }) {
  const byEffect = new Map();
  for (const p of products) {
    for (const effect of effectsOf(p)) byEffect.set(effect, [...(byEffect.get(effect) || []), productLabel(p)]);
  }

  return (
    <div className="panel">
      {products.length === 0 && <p className="muted">내 화장품을 넣으면 성분과 효과를 정리합니다.</p>}
      {products.length > 0 && (
        <>
          <h3 className="first">내 루틴이 하는 일</h3>
          <div className="chips">
            {[...byEffect].map(([effect, names]) => (
              <span key={effect} className="chip effect" title={names.join(", ")}>{effect} · {names.length}</span>
            ))}
          </div>
          <div className="ingredient-grid">
            {products.map((p) => {
              const actives = p.ingredients.filter((i) => i.active);
              const unknown = p.ingredients.filter((i) => i.family === UNKNOWN_FAMILY);
              return (
                <div key={p.id} className="ingredient-card">
                  <div className="name">{productLabel(p)}</div>
                  <div className="muted small">{CATEGORIES[p.category]}{p.manufacturer && ` · 제조 ${p.manufacturer}`}</div>
                  <div className="key">{actives.length ? actives.map(percentText).join(", ") : "활성 성분 없음 · 기본 제품"}</div>
                  <div className="chips">{effectsOf(p).map((e) => <span key={e} className="chip">{e}</span>)}</div>
                  {unknown.length > 0 && (
                    <p className="muted small">효과를 모르는 성분 {unknown.length}개: {unknown.map((i) => i.name).join(", ")}</p>
                  )}
                  {p.ingredients.length === 0 && <p className="muted small">성분 정보가 없습니다. '직접 등록'으로 전성분을 적으면 판단에 씁니다.</p>}
                  {p.ingredients.length > 0 && p.ingredients.every((i) => i.inferred) && (
                    <p className="muted small">성분표가 없어 제품명으로 추정한 성분입니다.</p>
                  )}
                  <details className="all">
                    <summary>전성분 보기</summary>
                    <p className="small">{p.ingredients.map(percentText).join(", ")}</p>
                  </details>
                </div>
              );
            })}
          </div>
        </>
      )}
    </div>
  );
}
