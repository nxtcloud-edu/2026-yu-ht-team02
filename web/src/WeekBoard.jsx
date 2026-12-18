// 가운데 한 주 루틴 보드. 아침 열과 저녁 열이 따로라서 한 주가 14개 열(슬라이드)이고, 열마다 칸 하나에 바르는 순서와 활성 성분 함량이 보인다.
// 보드는 좌우로 스크롤한다(칸이 길면 위아래로도). 스크롤하는 동안 가운데에 가까운 열은 또렷하게, 먼 열은 흐리게 바뀐다.
// 가운데 열의 요일과 때(아침·저녁)는 onFocus로 알려서 위 머리글과 배경이 따라 바뀌게 한다.
// 칸을 누르면 그때의 자세한 루틴을 연다.
import { forwardRef, useEffect, useImperativeHandle, useRef } from "react";
import { CATEGORIES, DAY_NAMES, KIND_NAMES, SLIDE_COUNT, SLOT_NAMES, percentText, slideAt, slideIndex } from "./labels.js";
import { useLabel } from "./ProductNames.jsx";

const EMPTY = { kind: "empty", steps: [] };

export function slotOf(plan, day, slot) {
  return plan ? plan.schedule[day][slot] : EMPTY;
}

// 이때 쓰는 제품이 걸린 겹침 규칙. 둘 다 이때 쓰면 배치가 피하지 못한 겹침이다.
export function conflictsAt(plan, info) {
  const here = new Set(info.steps.map((s) => s.id));
  return (plan?.conflicts || []).filter((c) => c.products.some((id) => here.has(id)));
}

// 저녁 칸 위의 짧은 글: 회복 밤이면 "회복", 활성 성분을 쓰면 그 성분 이름(두 개까지).
export function nightCaption(plan, day) {
  const night = slotOf(plan, day, "PM");
  if (night.kind === "recovery") return ["회복", "recovery"];
  if (night.kind !== "active") return ["", ""];
  const names = [...new Set(night.steps.flatMap((s) => s.actives.map((a) => a.name)))];
  return [names.slice(0, 2).join(" · "), "active"];
}

export function SunIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <circle cx="12" cy="12" r="4.2" fill="currentColor" />
      <path stroke="currentColor" strokeWidth="1.8" strokeLinecap="round"
        d="M12 2.6v2.1M12 19.3v2.1M2.6 12h2.1M19.3 12h2.1M5.4 5.4l1.5 1.5M17.1 17.1l1.5 1.5M5.4 18.6l1.5-1.5M17.1 6.9l1.5-1.5" />
    </svg>
  );
}

export function MoonIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M15.2 3.6a8.4 8.4 0 1 0 5.2 14.6A7 7 0 0 1 15.2 3.6z" fill="none" stroke="currentColor"
        strokeWidth="1.5" strokeLinejoin="round" />
    </svg>
  );
}

function Cell({ plan, day, slot, onOpen }) {
  const label = useLabel();
  const info = slotOf(plan, day, slot);
  // 칸에는 이때 실제로 함께 쓰게 된 겹침만 표시한다. 다른 날로 나눠 둔 규칙은 자세히 팝업에서 알려 준다.
  const here = new Set(info.steps.map((s) => s.id));
  const clashes = conflictsAt(plan, info).filter((c) => c.products.every((id) => here.has(id)));
  const avoid = clashes.some((c) => c.severity === "avoid");
  return (
    <button type="button" data-slot={slot} className={`cell ${slot === "AM" ? "sun" : "moon"} ${info.kind}`}
      aria-label={`${DAY_NAMES[day]} ${SLOT_NAMES[slot]} · ${KIND_NAMES[info.kind]} · 자세히 보기`}
      onClick={() => onOpen({ day, slot })}>
      <span className="cell-head">
        <span className="cell-icon">{slot === "AM" ? <SunIcon /> : <MoonIcon />}</span>
        <span className="cell-slot">{SLOT_NAMES[slot]}</span>
        <span className={`badge ${info.kind}`}>{KIND_NAMES[info.kind]}</span>
      </span>
      {info.steps.length === 0 && <span className="cell-empty">쓰는 제품 없음</span>}
      {info.steps.length > 0 && (
        <ol className="cell-steps">
          {info.steps.map((s, i) => (
            <li key={s.id} style={{ "--i": i }}>
              <span className="cell-order">{String(i + 1).padStart(2, "0")}</span>
              <span className="cell-text">
                <span className="cell-name">{label(s.id, s.name)}</span>
                <span className="cell-cat">{CATEGORIES[s.category]}</span>
                {s.actives.length > 0 && <span className="actives">{s.actives.map(percentText).join(", ")}</span>}
              </span>
            </li>
          ))}
        </ol>
      )}
      {clashes.length > 0 && (
        <span className={`cell-warn ${avoid ? "avoid" : "caution"}`}>함께 쓰는 주의 조합 {clashes.length}건</span>
      )}
      <span className="cell-more" aria-hidden="true">자세히 ↗</span>
    </button>
  );
}

const WeekBoard = forwardRef(function WeekBoard({ plan, today, focusDay, focusSlot, onFocus, onUserScroll, onOpen }, ref) {
  const scroller = useRef(null);
  const columns = useRef([]);
  const last = useRef({ day: -1, slot: "" });
  const focusIndex = slideIndex({ day: focusDay, slot: focusSlot });
  // index번째 열(0~13)을 가운데로 옮긴다. 위 미니 달력과 화살표 버튼이 부른다.
  useImperativeHandle(ref, () => ({
    scrollToSlide(index, smooth = true) {
      const box = scroller.current;
      const col = columns.current[index];
      if (!box || !col) return;
      const left = col.offsetLeft - (box.clientWidth - col.offsetWidth) / 2;
      box.scrollTo({ left, behavior: smooth ? "smooth" : "auto" });
    },
  }), []);
  // 스크롤 위치에서 열마다 가운데와의 거리(--near, 0~1)를 매기고, 가운데 열의 요일과 때를 알린다.
  // 프레임마다 React 상태를 바꾸지 않도록 열의 스타일 값은 직접 쓰고, 열이 바뀔 때만 onFocus를 부른다.
  useEffect(() => {
    const box = scroller.current;
    let frame = 0;
    function measure() {
      frame = 0;
      const middle = box.scrollLeft + box.clientWidth / 2;
      let best = 0;
      let bestDistance = Infinity;
      columns.current.forEach((col, index) => {
        if (!col) return;
        const distance = Math.abs(col.offsetLeft + col.offsetWidth / 2 - middle);
        col.style.setProperty("--near", Math.min(distance / (col.offsetWidth * 1.6), 1).toFixed(3));
        if (distance < bestDistance) { bestDistance = distance; best = index; }
      });
      // 뒤 배경 글씨가 스크롤보다 느리게 따라 움직이도록(시차) 보드를 감싼 곳에 가로 스크롤 값을 남긴다.
      box.parentElement.style.setProperty("--sx", String(box.scrollLeft));
      const { day, slot } = slideAt(best);
      if (day !== last.current.day || slot !== last.current.slot) {
        last.current = { day, slot };
        onFocus({ day, slot });
      }
    }
    const schedule = () => { if (!frame) frame = requestAnimationFrame(measure); };
    measure();
    // 사용자가 직접 밀거나 누르면(휠, 터치, 키보드) 화살표가 가려던 열은 잊고 지금 위치를 기준으로 삼는다.
    const byUser = () => onUserScroll?.();
    box.addEventListener("wheel", byUser, { passive: true });
    box.addEventListener("touchstart", byUser, { passive: true });
    box.addEventListener("keydown", byUser);
    box.addEventListener("scroll", schedule, { passive: true });
    window.addEventListener("resize", schedule);
    return () => {
      box.removeEventListener("wheel", byUser);
      box.removeEventListener("touchstart", byUser);
      box.removeEventListener("keydown", byUser);
      box.removeEventListener("scroll", schedule);
      window.removeEventListener("resize", schedule);
      cancelAnimationFrame(frame);
    };
  }, [onFocus, onUserScroll, plan]);
  return (
    <div ref={scroller} className="board-scroll" tabIndex={0}
      aria-label="한 주 루틴 보드. 좌우로 요일별 아침과 저녁을 한 칸씩 넘겨 봅니다">
      <div className="board" key={plan ? "plan" : "empty"}>
        {Array.from({ length: SLIDE_COUNT }, (_, index) => {
          const { day, slot } = slideAt(index);
          // 쓰는 성분이나 "회복"은 저녁 열에만 적는다(아침 열은 같은 높이만 비워 둔다).
          const [caption, tone] = slot === "PM" ? nightCaption(plan, day) : ["", ""];
          return (
            <section key={index} ref={(el) => { columns.current[index] = el; }} style={{ "--col": index }}
              className={`day-col ${slot === "AM" ? "am" : "pm"}${day === today ? " today" : ""}${index === focusIndex ? " focus" : ""}`}
              aria-label={`${DAY_NAMES[day]} ${SLOT_NAMES[slot]}`}>
              <header className="day-head">
                <span className="day-num">{String(day + 1).padStart(2, "0")}</span>
                <span className="day-name">{DAY_NAMES[day]}</span>
                {day === today && <span className="today-mark">TODAY</span>}
                <span className={`day-caption ${tone}`}>{caption}</span>
              </header>
              <Cell plan={plan} day={day} slot={slot} onOpen={onOpen} />
            </section>
          );
        })}
      </div>
    </div>
  );
});
export default WeekBoard;
