// 3. 성분과 효과: 내 화장품 전체가 하는 일(효과별 제품 수)과 제품마다 활성 성분 함량, 효과, 전성분.
import { UNKNOWN_FAMILY, effectsOf, percentText } from "./labels.js";

export default function IngredientsSection({ products }) {
  const byEffect = new Map();
  for (const p of products) {
    for (const effect of effectsOf(p)) byEffect.set(effect, [...(byEffect.get(effect) || []), p.name]);
  }

  return (
    <section className="card">
      <h2><span className="num">3</span>성분과 효과</h2>
      {products.length === 0 && <p className="muted">내 화장품을 넣으면 성분과 효과를 정리합니다.</p>}
      {products.length > 0 && (
        <>
          <h3>내 루틴이 하는 일</h3>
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
                  <div className="name">{p.name}</div>
                  <div className="muted small">{p.brand}</div>
                  <div className="key">{actives.length ? actives.map(percentText).join(", ") : "활성 성분 없음 · 기본 제품"}</div>
                  <div className="chips">{effectsOf(p).map((e) => <span key={e} className="chip">{e}</span>)}</div>
                  {unknown.length > 0 && (
                    <p className="muted small">효과를 모르는 성분 {unknown.length}개: {unknown.map((i) => i.name).join(", ")}</p>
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
    </section>
  );
}
