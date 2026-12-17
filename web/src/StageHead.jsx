// 보드 위 머리글. 보드에서 가운데 온 요일과 보고 있는 때(아침·저녁), 그때의 루틴 종류를 보인다.
// 오른쪽에는 한 주 요약 숫자, 아래에는 요일마다 아침·저녁 막대로 된 작은 한 주 달력이 있다. 달력을 누르면 보드가 그 요일로 간다.
import { DAY_LETTERS, DAY_NAMES, KIND_NAMES, SLOT_NAMES, SLOTS } from "./labels.js";
import { nightCaption, slotOf } from "./WeekBoard.jsx";

function Stat({ label, value, tone }) {
  return (
    <div className={`stat ${value ? tone || "" : ""}`}>
      <span className="stat-value">{value}</span>
      <span className="stat-label">{label}</span>
    </div>
  );
}

function Chevron({ back }) {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d={back ? "M15 5l-7 7 7 7" : "M9 5l7 7-7 7"} fill="none" stroke="currentColor" strokeWidth="1.8"
        strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export default function StageHead({ plan, focus, today, ownedCount, onPick, onStep }) {
  const info = slotOf(plan, focus.day, focus.slot);
  const avoid = (plan?.conflicts || []).filter((c) => c.severity === "avoid").length;
  const caution = (plan?.conflicts || []).length - avoid;
  return (
    <header className="stage-head">
      <div className="stage-title">
        <p className="eyebrow">이번 주 루틴{focus.day === today && " · 오늘"}</p>
        <h1>
          <span className="title-day">{DAY_NAMES[focus.day]}</span>
          <span className="title-slot">{SLOT_NAMES[focus.slot]}</span>
        </h1>
        <p className="title-kind">
          {plan ? `${KIND_NAMES[info.kind]} · 제품 ${info.steps.length}개` : "왼쪽 메뉴에서 피부와 화장품을 고르면 한 주 루틴이 채워집니다"}
        </p>
      </div>

      <div className="stats" aria-label="한 주 요약">
        <Stat label="내 화장품" value={ownedCount} />
        <Stat label="같은 날 금지" value={avoid} tone="avoid" />
        <Stat label="같은 때 주의" value={caution} tone="caution" />
        <Stat label="회복 밤" value={plan?.recovery.days.length ?? 0} tone="recovery" />
      </div>

      <nav className="mini-week" aria-label="요일로 가기">
        <button type="button" className="icon step" aria-label="앞 요일" onClick={() => onStep(-1)}><Chevron back /></button>
        <div className="mini-grid">
          {DAY_LETTERS.map((letter, day) => {
            const [caption, tone] = nightCaption(plan, day);
            return (
              <button key={day} type="button" className={`mini-day${day === today ? " today" : ""}`}
                aria-current={day === focus.day ? "true" : undefined}
                aria-label={`${DAY_NAMES[day]}로 가기`} onClick={() => onPick(day)}>
                <span className="mini-letter">{DAY_NAMES[day].slice(0, 1)}</span>
                {SLOTS.map((slot) => (
                  <span key={slot} className={`mini-tile ${slot === "AM" ? "sun" : "moon"} ${slotOf(plan, day, slot).kind}`} />
                ))}
                <span className={`mini-caption ${tone}`}>{caption}</span>
              </button>
            );
          })}
        </div>
        <button type="button" className="icon step" aria-label="다음 요일" onClick={() => onStep(1)}><Chevron /></button>
      </nav>
    </header>
  );
}
