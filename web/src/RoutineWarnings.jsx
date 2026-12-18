// 루틴 만들기 ②: 고른 제품끼리 함께 쓰면 위험하거나 주의할 성분 조합. AI와 규칙(DB)이 함께 알려 준다.
import { SEVERITY, productLabel } from "./labels.js";
const SOURCES = { ai: "AI 판단", rule: "DB 규칙", both: "AI·DB 규칙" };
export default function RoutineWarnings({ warnings, products, suggestion, loading, error }) {
  const byId = new Map(products.map((p) => [p.id, p]));
  const name = (id) => (byId.get(id) ? productLabel(byId.get(id)) : `제품 ${id}`);
  return (
    <section aria-label="위험한 성분 조합" aria-live="polite">
      <h3>② 같이 쓰면 안 되는 조합</h3>
      {error && <p className="notice avoid">추천을 불러오지 못했어요: {error}</p>}
      {suggestion?.note && <p className="notice caution">{suggestion.note}</p>}
      {loading && <p className="muted small">조합을 살펴보는 중이에요…</p>}
      {!loading && suggestion && suggestion.warnings.length === 0 && (
        <p className="muted">고른 제품 사이에서 찾은 위험한 조합은 없어요. 성분을 모르는 제품은 확인하지 못했을 수 있어요.</p>
      )}
      {!loading && !suggestion && !error && <p className="muted small">제품을 두 개 이상 고르면 함께 써도 되는지 알려 드려요.</p>}
      <ul className="warn-list">
        {(suggestion?.warnings || []).map((w) => (
          <li key={w.productIds.join("-")} className={`warn-item ${w.severity}`}>
            <div className="warn-head">
              <b>{SEVERITY[w.severity]}</b>
              <span className="muted small">{SOURCES[w.source]}</span>
            </div>
            <div className="small">{w.productIds.map(name).join("  ×  ")}</div>
            {w.ingredients.length > 0 && <div className="small muted">성분: {w.ingredients.join(" + ")}</div>}
            <div>{w.message}</div>
          </li>
        ))}
      </ul>
      {suggestion && <p className="muted small">{suggestion.disclaimer}</p>}
    </section>
  );
}
