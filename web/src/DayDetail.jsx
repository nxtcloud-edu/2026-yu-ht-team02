// 보드에서 고른 때의 루틴(팝업 안): 바르는 순서, 활성 성분 함량, 이때 같이 쓰면 안 되는 제품.
import { conflictsAt, slotOf } from "./WeekBoard.jsx";
import { CATEGORIES, KIND_NAMES, SEVERITY, percentText } from "./labels.js";
import { useLabel } from "./ProductNames.jsx";

export default function DayDetail({ plan, selected }) {
  const label = useLabel();
  const { day, slot } = selected;
  const info = slotOf(plan, day, slot);
  const usage = new Map((plan?.usage || []).map((u) => [u.id, u]));
  const here = new Set(info.steps.map((s) => s.id));
  return (
    <div aria-live="polite">
      <span className={`badge ${info.kind}`}>{KIND_NAMES[info.kind]}</span>
      {!plan && (
        <p className="muted">왼쪽 '내 피부'와 '내 화장품'에서 피부 타입과 쓰는 화장품을 고르면 보드가 채워집니다.</p>
      )}
      {plan && info.kind === "recovery" && <p className="note recovery">{plan.recovery.advice}</p>}
      {plan && info.steps.length === 0 && <p className="muted">이때 쓰는 제품이 없습니다.</p>}
      {info.steps.length > 0 && (
        <ol className="steps">
          {info.steps.map((s) => (
            <li key={s.id}>
              <span className="step-name">{label(s.id, s.name)}</span>
              <span className="muted small">{CATEGORIES[s.category]}</span>
              {s.actives.length > 0 && <span className="actives">{s.actives.map(percentText).join(", ")}</span>}
            </li>
          ))}
        </ol>
      )}
      {/* 겹침 규칙으로 묶인 다른 제품을 언제 쓰는지 함께 알려 준다. 둘 다 이때 쓰면 피하지 못한 겹침이다. */}
      {conflictsAt(plan, info).map((c) => {
        const other = c.products.find((id) => !here.has(id));
        const days = usage.get(other)?.days || [];
        return (
          <p key={c.products.join("-") + c.families.join("-")} className={`note ${c.severity}`}>
            <b>{SEVERITY[c.severity]}</b>
            {other === undefined
              ? <>{c.products.map((id, i) => label(id, c.names[i])).join(" + ")}을(를) 이때 함께 씁니다. </>
              : <>{label(other, c.names[c.products.indexOf(other)])}{days.length > 0 && <>은(는) {days.join("·")}에 씁니다</>}. </>}
            {c.advice}
          </p>
        );
      })}
    </div>
  );
}
