// 보드 위 머리글. 보드에서 가운데 온 요일과 보고 있는 때(아침·저녁)를 큰 글씨로 보이고, 바뀔 때마다 글자가 올라오며 바뀐다.
// 오른쪽에는 한 주 요약 숫자, 아래에는 해·달 칸으로 된 작은 한 주 달력이 있다. 달력 칸을 누르면 보드가 그 요일로 간다.
import { DAY_LETTERS, DAY_NAMES, KIND_NAMES, SLOT_NAMES, SLOTS } from "./labels.js";
import { MoonIcon, SunIcon, nightCaption, slotOf } from "./WeekBoard.jsx";

const DAY_CODES = ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"];

// 글자마다 조금씩 늦게 올라오게 한다. key가 바뀌면 다시 그려져 애니메이션이 처음부터 돈다.
function Reveal({ text, className }) {
  return (
    <span className={`reveal ${className}`} key={text} aria-label={text}>
      {[...text].map((ch, i) => (
        <span key={i} className="reveal-mask" aria-hidden="true">
          <span className="reveal-char" style={{ "--d": i }}>{ch === " " ? "\u00a0" : ch}</span>
        </span>
      ))}
    </span>
  );
}

function Stat({ label, value, tone }) {
  return (
    <div className={`stat ${tone || ""}`}>
      <Reveal text={String(value)} className="stat-value" />
      <span className="stat-label">{label}</span>
    </div>
  );
}

export default function StageHead({ plan, focus, today, ownedCount, onPick, onStep }) {
  const info = slotOf(plan, focus.day, focus.slot);
  const avoid = (plan?.conflicts || []).filter((c) => c.severity === "avoid").length;
  const caution = (plan?.conflicts || []).length - avoid;
  return (
    <header className="stage-head">
      <div className="stage-title">
        <p className="eyebrow">SKIN · ROUTINE · CALENDAR <span>/ {DAY_CODES[focus.day]} {focus.slot}</span></p>
        <h1>
          <Reveal text={DAY_NAMES[focus.day]} className="title-day" />
          <span className={`title-slot ${focus.slot === "AM" ? "sun" : "moon"}`} key={focus.slot}>
            {focus.slot === "AM" ? <SunIcon /> : <MoonIcon />}{SLOT_NAMES[focus.slot]}
          </span>
        </h1>
        <p className="title-kind" key={`${focus.day}${focus.slot}${info.kind}`}>
          {plan ? `${KIND_NAMES[info.kind]} · 제품 ${info.steps.length}개` : "왼쪽 메뉴에서 피부와 화장품을 고르면 한 주 루틴이 채워집니다"}
        </p>
      </div>

      <div className="stats" aria-label="한 주 요약">
        <Stat label="내 화장품" value={ownedCount} />
        <Stat label="같은 날 금지" value={avoid} tone={avoid ? "avoid" : ""} />
        <Stat label="같은 때 주의" value={caution} tone={caution ? "caution" : ""} />
        <Stat label="회복 밤" value={plan?.recovery.days.length ?? 0} tone="recovery" />
      </div>

      <nav className="mini-week" aria-label="요일로 가기">
        <button type="button" className="icon step" aria-label="앞 요일" onClick={() => onStep(-1)}>←</button>
        <div className="mini-grid" style={{ "--focus": focus.day }}>
          <i className="mini-focus" aria-hidden="true" />
          {DAY_LETTERS.map((letter, day) => {
            const [caption, tone] = nightCaption(plan, day);
            return (
              <button key={day} type="button" className={`mini-day${day === today ? " today" : ""}`}
                aria-current={day === focus.day ? "true" : undefined}
                aria-label={`${DAY_NAMES[day]}로 가기`} onClick={() => onPick(day)}>
                <span className="mini-letter">{letter}</span>
                {SLOTS.map((slot) => (
                  <span key={slot} className={`mini-tile ${slot === "AM" ? "sun" : "moon"} ${slotOf(plan, day, slot).kind}`}>
                    {slot === "AM" ? <SunIcon /> : <MoonIcon />}
                  </span>
                ))}
                <span className={`mini-caption ${tone}`}>{caption}</span>
              </button>
            );
          })}
        </div>
        <button type="button" className="icon step" aria-label="다음 요일" onClick={() => onStep(1)}>→</button>
      </nav>
    </header>
  );
}
