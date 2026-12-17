// 달력에서 고른 때의 루틴: 바르는 순서, 활성 성분 함량, 이때 같이 쓰면 안 되는 제품.
import { slotOf } from "./Calendar.jsx";
import { CATEGORIES, DAY_NAMES, KIND_NAMES, SEVERITY, SLOT_NAMES, percentText } from "./labels.js";

export default function DayDetail({ plan, selected }) {
  const { day, slot } = selected;
  const info = slotOf(plan, day, slot);
  const usage = new Map((plan?.usage || []).map((u) => [u.id, u]));
  const here = new Set(info.steps.map((s) => s.id));
  // 이때 쓰는 제품과 겹침 규칙으로 묶인 다른 제품. 다른 제품을 언제 쓰는지 함께 알려 준다.
  const pairs = (plan?.conflicts || []).filter((c) => c.products.filter((id) => here.has(id)).length === 1);

  return (
    <section className="card detail" aria-live="polite">
      <div className="detail-head">
        <h2>{DAY_NAMES[day]} {SLOT_NAMES[slot]}</h2>
        <span className={`badge ${info.kind}`}>{KIND_NAMES[info.kind]}</span>
      </div>
      {!plan && (
        <p className="muted">아래에서 피부 타입과 쓰는 화장품을 고르면 달력이 채워집니다. 칸을 누르면 그때의 루틴이 여기에 나옵니다.</p>
      )}
      {plan && info.kind === "recovery" && <p className="note recovery">{plan.recovery.advice}</p>}
      {plan && info.steps.length === 0 && <p className="muted">이때 쓰는 제품이 없습니다.</p>}
      {info.steps.length > 0 && (
        <ol className="steps">
          {info.steps.map((s) => (
            <li key={s.id}>
              <span className="step-name">{s.name}</span>
              <span className="muted small">{CATEGORIES[s.category]}</span>
              {s.actives.length > 0 && <span className="actives">{s.actives.map(percentText).join(", ")}</span>}
            </li>
          ))}
        </ol>
      )}
      {pairs.map((c) => {
        const other = c.products.find((id) => !here.has(id));
        const days = usage.get(other)?.days || [];
        return (
          <p key={c.products.join("-") + c.families.join("-")} className={`note ${c.severity}`}>
            <b>{SEVERITY[c.severity]}</b> {c.names[c.products.indexOf(other)]}
            {days.length > 0 && <>은(는) {days.join("·")}에 씁니다</>}. {c.advice}
          </p>
        );
      })}
    </section>
  );
}
