// 보드 위 머리글. 보드에서 가운데 온 요일과 보고 있는 때(아침·저녁)를 큰 글씨로 보이고, 바뀔 때마다 글자가 올라오며 바뀐다.
// 오른쪽에는 작은 한 주 달력(해·달 칸)과 그 아래 한 주 요약 숫자가 있다.
// 해·달 칸을 누르면 보드가 그 요일의 아침·저녁으로 가고, 요일 글자를 누르면 보고 있는 때는 그대로 요일만 옮긴다.
// 화살표는 아침 → 저녁 → 다음 날 아침 순으로 한 단계씩 넘긴다.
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

export default function StageHead({ plan, focus, today, ownedCount, onPick, onStep, children }) {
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
          {plan ? `${KIND_NAMES[info.kind]} · 제품 ${info.steps.length}개` : "왼쪽에서 내 피부 → 필요 성분 → 루틴 만들기 순서로 고르면 한 주 루틴이 채워집니다"}
        </p>
      </div>

      <div className="stats" aria-label="한 주 요약">
        <Stat label="고른 제품" value={ownedCount} />
        <Stat label="같은 날 금지" value={avoid} tone={avoid ? "avoid" : ""} />
        <Stat label="같은 때 주의" value={caution} tone={caution ? "caution" : ""} />
        <Stat label="회복 밤" value={plan?.recovery.days.length ?? 0} tone="recovery" />
      </div>

      {children && <div className="stage-vanity">{children}</div>}
      <nav className="mini-week" aria-label="요일로 가기">
        <button type="button" className="icon step" aria-label="앞 단계(이전 아침·저녁)" onClick={() => onStep(-1)}>←</button>
        <div className="mini-grid" style={{ "--focus": focus.day }}>
          <i className="mini-focus" aria-hidden="true" />
          {DAY_LETTERS.map((letter, day) => {
            const [caption, tone] = nightCaption(plan, day);
            return (
              <div key={day} className={`mini-day${day === today ? " today" : ""}`} role="group" aria-label={DAY_NAMES[day]}>
                <button type="button" className="mini-letter" aria-current={day === focus.day ? "true" : undefined}
                  aria-label={`${DAY_NAMES[day]}로 가기`} onClick={() => onPick(day)}>{letter}</button>
                {SLOTS.map((slot) => {
                  const picked = day === focus.day && slot === focus.slot;
                  return (
                    <button key={slot} type="button" aria-pressed={picked}
                      className={`mini-tile ${slot === "AM" ? "sun" : "moon"} ${slotOf(plan, day, slot).kind}${picked ? " picked" : ""}`}
                      aria-label={`${DAY_NAMES[day]} ${SLOT_NAMES[slot]}로 가기`} onClick={() => onPick(day, slot)}>
                      {slot === "AM" ? <SunIcon /> : <MoonIcon />}
                    </button>
                  );
                })}
                <span className={`mini-caption ${tone}`}>{caption}</span>
              </div>
            );
          })}
        </div>
        <button type="button" className="icon step" aria-label="다음 단계(다음 아침·저녁)" onClick={() => onStep(1)}>→</button>
      </nav>
    </header>
  );
}
