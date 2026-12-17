// 한 주 아침·저녁 루틴 달력. 진한 칸은 활성 성분을 쓰는 때, 연한 칸은 기본·회복 루틴이다.
import { DAY_LETTERS, DAY_NAMES, KIND_NAMES, SLOT_NAMES, SLOTS } from "./labels.js";

const EMPTY = { kind: "empty", steps: [] };

export function slotOf(plan, day, slot) {
  return plan ? plan.schedule[day][slot] : EMPTY;
}

function SunIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <circle cx="12" cy="12" r="4.2" fill="currentColor" />
      <path stroke="currentColor" strokeWidth="1.8" strokeLinecap="round"
        d="M12 2.6v2.1M12 19.3v2.1M2.6 12h2.1M19.3 12h2.1M5.4 5.4l1.5 1.5M17.1 17.1l1.5 1.5M5.4 18.6l1.5-1.5M17.1 6.9l1.5-1.5" />
    </svg>
  );
}

function MoonIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M15.2 3.6a8.4 8.4 0 1 0 5.2 14.6A7 7 0 0 1 15.2 3.6z" fill="none" stroke="currentColor"
        strokeWidth="1.5" strokeLinejoin="round" />
    </svg>
  );
}

// 저녁 칸 아래의 짧은 글: 회복 밤이면 "회복", 활성 성분을 쓰면 그 성분 이름(두 개까지).
function nightCaption(plan, day) {
  const night = slotOf(plan, day, "PM");
  if (night.kind === "recovery") return ["회복", "recovery"];
  if (night.kind !== "active") return ["", ""];
  const names = [...new Set(night.steps.flatMap((s) => s.actives.map((a) => a.name)))];
  return [names.slice(0, 2).join(" · "), "active"];
}

export default function Calendar({ plan, selected, onSelect }) {
  return (
    <div className="calendar" role="group" aria-label="한 주 루틴 달력">
      {DAY_LETTERS.map((letter, day) => (
        <div key={`letter${day}`} className="letter" aria-hidden="true">{letter}</div>
      ))}
      {SLOTS.map((slot) => DAY_LETTERS.map((_, day) => {
        const info = slotOf(plan, day, slot);
        const on = selected.day === day && selected.slot === slot;
        return (
          <button key={`${slot}${day}`} type="button" aria-pressed={on}
            className={`tile ${slot === "AM" ? "sun" : "moon"} ${info.kind}${on ? " selected" : ""}`}
            aria-label={`${DAY_NAMES[day]} ${SLOT_NAMES[slot]} · ${KIND_NAMES[info.kind]}`}
            onClick={() => onSelect({ day, slot })}>
            {slot === "AM" ? <SunIcon /> : <MoonIcon />}
          </button>
        );
      }))}
      {DAY_LETTERS.map((_, day) => {
        const [text, tone] = nightCaption(plan, day);
        return <div key={`caption${day}`} className={`caption ${tone}`}>{text}</div>;
      })}
    </div>
  );
}
