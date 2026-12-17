// 고민별 추천(팝업): 고민 → 필요한 성분 → 추천 제품. 다섯 가지로 정렬하고, 바로 내 루틴에 넣는다.
import { CATEGORIES, SENSITIVE, percentText, productLabel, won } from "./labels.js";

function RecommendRow({ product, have, warnSensitive, onOwned }) {
  return (
    <li className="rec-row">
      <div className="rec-text">
        <div className="name">{productLabel(product)}</div>
        <div className="muted small">{CATEGORIES[product.category]}{product.manufacturer && ` · 제조 ${product.manufacturer}`}</div>
        <div className="facts">
          <span className="fact key">{product.matched.map(percentText).join(", ")}</span>
          {/* 모르는 값(후기 수 0, 용량 없음)은 0으로 보이지 않게 뺀다. */}
          <span className="fact">★ {product.rating.toFixed(1)}{product.reviewCount > 0 && ` · 후기 ${product.reviewCount.toLocaleString("ko-KR")}`}</span>
          <span className="fact">{won(product.price)}{product.pricePerMl != null && ` · ml당 ${won(product.pricePerMl)}`}</span>
          {warnSensitive && <span className="fact warn">민감성 주의</span>}
        </div>
      </div>
      <button type="button" className={`small${have ? " on" : ""}`} onClick={() => onOwned(product.id, !have)}>
        {have ? "루틴에 있음" : "루틴에 넣기"}
      </button>
    </li>
  );
}

export default function RecommendSection({ recs, error, sorts, sort, onSort, hasConcerns, owned, skinType, onOwned }) {
  return (
    <div className="panel">
      <div className="panel-head">
        <span className="muted small">고민마다 필요한 성분과 그 성분이 든 제품입니다.</span>
        <label className="sort">정렬
          <select className="field" value={sort} onChange={(e) => onSort(e.target.value)}>
            {sorts.map((s) => <option key={s.code} value={s.code}>{s.name}</option>)}
          </select>
        </label>
      </div>
      {!hasConcerns && <p className="muted">'내 피부'에서 피부 고민을 고르면 필요한 성분과 추천 제품을 보여 드립니다.</p>}
      {hasConcerns && error && <p className="notice avoid">추천을 불러오지 못했습니다: {error}</p>}
      {hasConcerns && recs?.concerns.map((concern) => (
        <div key={concern.code} className="rec-block">
          <h3>{concern.name}</h3>
          <ul className="need">
            {concern.ingredients.map((i) => <li key={i.name}><b>{i.name}</b> <span className="muted">{i.why}</span></li>)}
          </ul>
          {concern.products.length === 0 && <p className="muted small">이 성분이 든 제품이 아직 DB에 없습니다.</p>}
          <ol className="rec-list">
            {concern.products.map((p) => (
              <RecommendRow key={p.id} product={p} have={owned.includes(p.id)} onOwned={onOwned}
                warnSensitive={skinType === SENSITIVE && p.irritation >= 3} />
            ))}
          </ol>
          {concern.total > concern.products.length && (
            <p className="muted small">이 성분이 든 제품 {concern.total}개 가운데 {concern.products.length}개를 보입니다.</p>
          )}
        </div>
      ))}
    </div>
  );
}
