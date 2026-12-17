// 1. 내 피부: 피부 타입(하나)과 피부 고민(여러 개).

function Pill({ on, onClick, children }) {
  return (
    <button type="button" className={`pill${on ? " on" : ""}`} aria-pressed={on} onClick={onClick}>{children}</button>
  );
}

export default function SkinSection({ skinTypes, concerns, skinType, myConcerns, onSkinType, onToggleConcern }) {
  const current = skinTypes.find((t) => t.code === skinType);
  return (
    <section className="card">
      <h2><span className="num">1</span>내 피부</h2>
      <h3>피부 타입</h3>
      <div className="pills" role="group" aria-label="피부 타입">
        {skinTypes.map((t) => (
          <Pill key={t.code} on={t.code === skinType} onClick={() => onSkinType(t.code)}>{t.name}</Pill>
        ))}
      </div>
      {current && (
        <p className="muted">{current.description} · 자극이 센 성분을 쓸 때 회복 밤 주 {current.recoveryNights}회</p>
      )}
      <h3>피부 고민 <span className="muted small">여러 개 고를 수 있습니다</span></h3>
      <div className="pills" role="group" aria-label="피부 고민">
        {concerns.map((c) => (
          <Pill key={c.code} on={myConcerns.includes(c.code)} onClick={() => onToggleConcern(c.code)}>{c.name}</Pill>
        ))}
      </div>
    </section>
  );
}
