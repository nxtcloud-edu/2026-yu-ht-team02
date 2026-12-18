// 루틴 만들기 ③: 한 주 사용법. 고른 제품을 한 주 보드에 어떻게 배치했는지 알려 준다.
// 같이 쓰면 안 되는 조합은 ②에서 알리므로 여기서는 성분 중복, 배치 경고, 회복 밤, 제품별 사용법만 보인다.
import { SLOT_NAMES } from "./labels.js";
import { useLabel } from "./ProductNames.jsx";
function Notice({ tone, tag, title }) {
  return (
    <div className={`notice ${tone}`}>
      <b>{tag && <span className="tag">{tag}</span>}{title}</b>
    </div>
  );
}
function Recovery({ recovery }) {
  const label = useLabel();
  if (!recovery.needed) {
    return (
      <div className="recovery-card">
        <b>회복 밤이 따로 필요하지 않아요</b>
        <p className="muted small">자극이 센 성분(레티놀, AHA, BHA, 과산화벤조일)이 없어 매일 기본 루틴으로 충분해요.</p>
      </div>
    );
  }
  return (
    <div className="recovery-card">
      <b>회복 밤 · 주 {recovery.needed}회</b>
      <p>{recovery.days.length ? `${recovery.days.map((d) => `${d}요일`).join(", ")} 저녁` : "이번 주에는 비울 밤이 없어요"}</p>
      <p className="muted small">{recovery.advice}</p>
      {recovery.products.length > 0 && (
        <p className="small">이 밤에 쓸 제품: {recovery.productIds.map((id, i) => label(id, recovery.products[i])).join(", ")}</p>
      )}
      {recovery.missing && <p className="small">진정·장벽 제품이 없어요. 보습 단계에 하나 넣어 두면 회복 밤에 써요.</p>}
    </div>
  );
}
export default function WeekGuide({ plan, error }) {
  const label = useLabel();
  return (
    <section aria-label="한 주 사용법">
      <h3>③ 한 주 사용법</h3>
      {error && <Notice tone="avoid" title={`한 주 루틴을 만들지 못했어요: ${error}`} />}
      {!plan && !error && <p className="muted small">제품을 고르면 한 주 보드에 어떻게 나눠 쓰는지 알려 드려요.</p>}
      {plan && (
        <>
          <div className="notices">
            {plan.duplicates.map((d) => (
              <Notice key={d.family} tone="info" tag="중복" title={`${d.family}이(가) ${d.products.length}개 제품에 있어요: ${d.productIds.map((id, i) => label(id, d.products[i])).join(", ")}`} />
            ))}
            {plan.warnings.map((w) => <Notice key={w} tone="caution" tag="배치" title={w} />)}
          </div>
          <Recovery recovery={plan.recovery} />
          <h4>제품별 사용법</h4>
          <div className="usage">
            {plan.usage.map((u) => (
              <div key={u.id} className="usage-item">
                <b>{label(u.id, u.name)}</b>
                <span className="muted">
                  {u.slots.map((s) => SLOT_NAMES[s]).join(", ")} · {u.startPerWeek >= 7 ? "매일" : `주 ${u.startPerWeek}회 (${u.days.join(", ")})`}
                </span>
                {u.ramp && <div className="small">{u.ramp}</div>}
                {u.notes.map((n) => <div key={n} className="muted small">{n}</div>)}
              </div>
            ))}
          </div>
        </>
      )}
    </section>
  );
}
