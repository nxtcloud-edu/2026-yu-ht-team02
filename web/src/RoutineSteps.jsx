// 루틴 만들기 ③: 세안부터 단계마다 제품을 카탈로그에서 고른다. 한 단계를 채우면 비어 있는 다른 단계에 추천 제품이 뜬다.
import { useState } from "react";
import { ROUTINE_STEPS, productFacts, productLabel, searchProducts } from "./labels.js";
function Thumb({ photo }) {
  return photo
    ? <img className="thumb lg" src={photo} alt="" loading="lazy" decoding="async" />
    : <span className="thumb ph lg" aria-hidden="true" />;
}
function ProductRow({ product, action, children }) {
  const facts = productFacts(product);
  return (
    <div className="step-product">
      <Thumb photo={product.photo} />
      <div className="line">
        <div className="name">{productLabel(product)}</div>
        {facts.length > 0 && <div className="muted small">{facts.join(" · ")}</div>}
        {children}
      </div>
      {action}
    </div>
  );
}
// 단계 하나의 제품 고르기. 검색어로 좁히고, 그 단계 제품만 보인다.
function Picker({ category, products, onPick, onClose }) {
  const [query, setQuery] = useState("");
  const mine = products.filter((p) => p.category === category);
  const found = searchProducts(mine, query).slice(0, 30);
  return (
    <div className="step-picker">
      <input type="search" className="field" value={query} onChange={(e) => setQuery(e.target.value)}
        placeholder="제품명이나 브랜드로 찾기" aria-label="제품 찾기" autoFocus />
      <div className="catalog">
        {found.length === 0 && <p className="muted small">맞는 제품이 없어요.</p>}
        {found.map(({ product }) => (
          <div key={product.id} className="catalog-row">
            <ProductRow product={product} action={<button type="button" className="small" onClick={() => onPick(product.id)}>고르기</button>} />
          </div>
        ))}
      </div>
      <button type="button" className="small" onClick={onClose}>닫기</button>
    </div>
  );
}
export default function RoutineSteps({ products, steps, onSet, suggestion, loading }) {
  const [open, setOpen] = useState(null);   // 제품 고르기를 펼친 단계
  const byStep = new Map((suggestion?.steps || []).map((s) => [s.step, s]));
  const byId = new Map(products.map((p) => [p.id, p]));
  return (
    <ol className="route-steps">
      {ROUTINE_STEPS.map((step, index) => {
        const chosen = byId.get(steps[step.code]);
        const picks = byStep.get(step.code)?.picks || [];
        return (
          <li key={step.code} className={`route-step${chosen ? " done" : ""}`}>
            <div className="route-head">
              <span className="route-num">{index + 1}</span>
              <div>
                <b>{step.name}</b>
                <div className="muted small">{step.hint}</div>
              </div>
              {chosen
                ? <button type="button" className="small" onClick={() => onSet(step.code, null)}>빼기</button>
                : <button type="button" className="small" aria-expanded={open === step.code}
                    onClick={() => setOpen(open === step.code ? null : step.code)}>제품 고르기</button>}
            </div>
            {chosen && <ProductRow product={chosen} />}
            {!chosen && open === step.code && (
              <Picker category={step.code} products={products} onClose={() => setOpen(null)}
                onPick={(id) => { onSet(step.code, id); setOpen(null); }} />
            )}
            {!chosen && loading && open !== step.code && <p className="muted small" aria-live="polite">추천 제품을 찾는 중이에요…</p>}
            {!chosen && !loading && picks.length > 0 && (
              <div className="picks" aria-label={`${step.name} 추천 제품`}>
                <span className="muted small">이 제품들은 어때요?</span>
                {picks.map((pick) => (
                  <ProductRow key={pick.productId} product={pick.product}
                    action={<button type="button" className="small" onClick={() => onSet(step.code, pick.productId)}>넣기</button>}>
                    {pick.reason && <div className="small">{pick.reason}</div>}
                    {pick.caution && <div className="pick-caution small">⚠ {pick.caution}</div>}
                  </ProductRow>
                ))}
              </div>
            )}
          </li>
        );
      })}
    </ol>
  );
}
