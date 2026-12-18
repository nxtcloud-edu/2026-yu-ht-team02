// 왼쪽 버튼 줄. 내 피부 → 필요 성분 → 루틴 만들기 순서로 모달 하나씩을 연다. 숫자 표시는 고른 고민, 성분, 단계 수다.
const ICONS = {
  skin: "M12 3c3.5 3.6 6 6.8 6 10a6 6 0 0 1-12 0c0-3.2 2.5-6.4 6-10z",
  needs: "M9 3h6M10 3v6l-5 9a2 2 0 0 0 1.8 3h10.4a2 2 0 0 0 1.8-3l-5-9V3M7.5 15h9",
  routine: "M5 6h14M5 12h14M5 18h9M16.5 16.5l1.8 1.8 3-3.4",
};
// 모달 크기: 내 피부는 작게, 필요 성분과 루틴 만들기는 넓게
export const PANELS = [
  { key: "skin", label: "내 피부", title: "내 피부" },
  { key: "needs", label: "필요 성분", title: "필요 성분", wide: true },
  { key: "routine", label: "루틴 만들기", title: "루틴 만들기", wide: true },
];
export default function Sidebar({ current, counts, onOpen }) {
  return (
    <nav className="side" aria-label="메뉴">
      <div className="logo" aria-hidden="true">s.</div>
      {PANELS.map((p) => (
        <button key={p.key} type="button" className={`side-btn${current === p.key ? " on" : ""}`}
          aria-haspopup="dialog" onClick={() => onOpen(p.key)}>
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d={ICONS[p.key]} fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round"
              strokeLinejoin="round" />
          </svg>
          <span>{p.label}</span>
          {counts[p.key] > 0 && <i className={`count ${p.key}`}>{counts[p.key]}</i>}
        </button>
      ))}
    </nav>
  );
}
