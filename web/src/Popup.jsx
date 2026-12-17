// 옆 메뉴 버튼과 보드 칸이 여는 팝업. 브라우저의 <dialog>를 써서 Esc로 닫고, 열린 동안 뒤 화면에 초점이 가지 않는다.
// side는 왼쪽 메뉴 옆에서 미끄러져 나오는 판, 아니면 가운데에 뜨는 창이다. 바깥(어두운 곳)을 눌러도 닫는다.
// 내용은 열려 있을 때만 그리고, 제목이 바뀌면(다른 메뉴로 바꾸면) 내용이 다시 올라오며 바뀐다.
import { useEffect, useRef } from "react";

export default function Popup({ title, open, wide, side, onClose, children }) {
  const ref = useRef(null);

  useEffect(() => {
    const dialog = ref.current;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);

  return (
    <dialog ref={ref} className={`popup${side ? " sheet" : ""}${wide ? " wide" : ""}`} aria-label={title}
      onClose={onClose} onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      {open && (
        <div className="popup-inner" key={title}>
          <header className="popup-head">
            <h2>{title}</h2>
            <button type="button" className="icon" aria-label="닫기" onClick={onClose}>
              <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">
                <path d="M6 6l12 12M18 6L6 18" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
              </svg>
            </button>
          </header>
          <div className="popup-body">{children}</div>
        </div>
      )}
    </dialog>
  );
}
