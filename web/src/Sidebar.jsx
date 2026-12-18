// 왼쪽 버튼 줄. 버튼마다 팝업 하나를 연다. 숫자 표시는 넣은 제품 수, 주의할 것 수, 고른 고민 수다.
const ICONS = {
  skin: "M12 3c3.5 3.6 6 6.8 6 10a6 6 0 0 1-12 0c0-3.2 2.5-6.4 6-10z",
  products: "M9 3h6v3H9zM7.5 6h9l1 4v9a2 2 0 0 1-2 2h-7a2 2 0 0 1-2-2v-9zM6.5 12h11",
  ingredients: "M9 3h6M10 3v6l-5 9a2 2 0 0 0 1.8 3h10.4a2 2 0 0 0 1.8-3l-5-9V3M7.5 15h9",
  rules: "M12 3l9.5 17h-19zM12 10v4.5M12 17.2v.3",
  recommend: "M12 3.5l2.6 5.3 5.8.8-4.2 4.1 1 5.8-5.2-2.7-5.2 2.7 1-5.8-4.2-4.1 5.8-.8z",
};

export const PANELS = [
  { key: "skin", label: "내 피부", title: "내 피부" },
  { key: "products", label: "내 화장품", title: "내가 쓰는 화장품", wide: true },
  { key: "ingredients", label: "성분", title: "성분과 효과", wide: true },
  { key: "rules", label: "주의 조합", title: "주의 조합과 회복 루틴" },
  { key: "recommend", label: "추천", title: "고민별 추천" },
];

// "내 루틴"은 팝업이 아니라 화면을 바꾼다(루틴 만들기 화면 ↔ 한 주 보드).
const ROUTINE_ICON = "M4 6h16M4 12h10M4 18h7M16.5 15.5l2 2 3.5-4";

export default function Sidebar({ current, counts, onOpen, view, onRoutine }) {
  return (
    <nav className="side" aria-label="메뉴">
      <div className="logo" aria-hidden="true">s.</div>
      <button type="button" className={`side-btn${view === "routine" && !current ? " on" : ""}`}
        aria-current={view === "routine" ? "page" : undefined} onClick={onRoutine}>
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d={ROUTINE_ICON} fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round"
            strokeLinejoin="round" />
        </svg>
        <span>내 루틴</span>
      </button>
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
