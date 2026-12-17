// 주의 조합과 회복 루틴(팝업): 위험 조합, 성분 중복, 배치 경고, 회복 밤, 제품별 사용법.
import { SEVERITY, SLOT_NAMES } from "./labels.js";
import { useLabel } from "./ProductNames.jsx";

function Notice({ tone, tag, title, children }) {
  return (
    <div className={`notice ${tone}`}>
      <b>{tag && <span className="tag">{tag}</span>}{title}</b>
      {children && <div>{children}</div>}
    </div>
  );
}

function Recovery({ recovery, onShowConcern }) {
  const label = useLabel();
  if (!recovery.needed) {
    return (
      <div className="recovery-card">
        <b>회복 밤이 따로 필요하지 않습니다</b>
        <p className="muted small">자극이 센 성분(레티놀, AHA, BHA, 과산화벤조일)이 없어 매일 기본 루틴으로 충분합니다.</p>
      </div>
    );
  }
  return (
    <div className="recovery-card">
      <b>회복 밤 · 주 {recovery.needed}회</b>
      <p>{recovery.days.length ? `${recovery.days.map((d) => `${d}요일`).join(", ")} 저녁` : "이번 주에는 비울 밤이 없습니다"}</p>
      <p className="muted small">{recovery.advice}</p>
      {recovery.products.length > 0 && (
        <p className="small">이 밤에 쓸 내 제품: {recovery.productIds.map((id, i) => label(id, recovery.products[i])).join(", ")}</p>
      )}
      {recovery.missing && (
        <>
          <p className="small">진정·장벽 제품이 없습니다. 하나 넣어 두면 회복 밤에 씁니다.</p>
          <button type="button" className="small" onClick={() => onShowConcern("barrier")}>장벽 제품 추천 보기</button>
        </>
      )}
    </div>
  );
}

export default function RulesSection({ plan, error, onShowConcern }) {
  const label = useLabel();
  const empty = plan && !plan.conflicts.length && !plan.duplicates.length && !plan.warnings.length;
  return (
    <div className="panel">
      {error && <Notice tone="avoid" title={`루틴을 만들지 못했습니다: ${error}`} />}
      {!plan && !error && <p className="muted">내 화장품을 넣으면 같이 쓰면 안 되는 조합과 회복 루틴을 알려 드립니다.</p>}
      {plan && (
        <>
          <div className="notices">
            {plan.conflicts.map((c) => (
              <Notice key={c.products.join("-") + c.families.join("-")} tone={c.severity} tag={SEVERITY[c.severity]}
                title={`${label(c.products[0], c.names[0])} + ${label(c.products[1], c.names[1])}`}>
                {c.families.join(" · ")}: {c.advice} <span className="muted">(근거: {c.source})</span>
              </Notice>
            ))}
            {plan.duplicates.map((d) => (
              <Notice key={d.family} tone="info" tag="중복" title={`${d.family}이(가) ${d.products.length}개 제품에 있습니다`}>
                {d.productIds.map((id, i) => label(id, d.products[i])).join(", ")}
              </Notice>
            ))}
            {plan.warnings.map((w) => <Notice key={w} tone="caution" tag="배치" title={w} />)}
            {empty && <Notice tone="ok" title="같이 쓰면 안 되는 조합이 없습니다." />}
          </div>
          <Recovery recovery={plan.recovery} onShowConcern={onShowConcern} />
          <h3>제품별 사용법</h3>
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
    </div>
  );
}
