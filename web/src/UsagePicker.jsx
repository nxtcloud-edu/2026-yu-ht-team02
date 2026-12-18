// 루틴 만들기: 고른 제품을 언제 쓸지(아침·저녁, 요일)를 정한다. 비워 두면 "자동"이라 추천 배치를 따른다.
// 추천(recommended)은 규칙으로 정한 때와 요일이고, AI가 쓴 이유가 붙는다. "추천대로"로 한 번에 적용한다.
import { WEEKDAYS, matchesRecommendation, whenText } from "./labels.js";
const SLOT_LABELS = [["AM", "아침"], ["PM", "저녁"]];
export default function UsagePicker({ choice, recommended, onToggle, onApply, onClear }) {
  const slots = choice?.slots || [];
  const days = choice?.days || [];
  const custom = slots.length > 0 || days.length > 0;
  const same = recommended && matchesRecommendation(choice, recommended);
  return (
    <div className="usage-picker">
      {recommended && (
        <div className="usage-rec">
          <span className="usage-rec-label">추천</span>
          <b>{whenText(recommended.slots, recommended.days)}</b>
          <span className="muted small">주 {recommended.perWeek}회</span>
          {same
            ? <span className="usage-rec-on small">추천대로 쓰는 중</span>
            : <button type="button" className="small" onClick={onApply}>추천대로</button>}
          {recommended.reason && <p className="small usage-reason">{recommended.reason}</p>}
        </div>
      )}
      <div className="usage-row" role="group" aria-label="쓰는 때">
        <span className="usage-label">때</span>
        {SLOT_LABELS.map(([code, label]) => (
          <button key={code} type="button" className={`small${slots.includes(code) ? " on" : ""}`}
            aria-pressed={slots.includes(code)} onClick={() => onToggle("slots", code)}>{label}</button>
        ))}
        {slots.length === 0 && <span className="muted small">자동</span>}
      </div>
      <div className="usage-row" role="group" aria-label="쓰는 요일">
        <span className="usage-label">요일</span>
        {WEEKDAYS.map((name, day) => (
          <button key={name} type="button" className={`small day${days.includes(day) ? " on" : ""}`}
            aria-pressed={days.includes(day)} aria-label={`${name}요일`} onClick={() => onToggle("days", day)}>{name}</button>
        ))}
        {days.length === 0 && <span className="muted small">자동</span>}
      </div>
      {custom && (
        <div className="usage-foot">
          <span className="muted small">내가 정한 대로 쓰는 중: {whenText(slots, days) || "자동"}</span>
          <button type="button" className="small" onClick={onClear}>자동으로</button>
        </div>
      )}
    </div>
  );
}
