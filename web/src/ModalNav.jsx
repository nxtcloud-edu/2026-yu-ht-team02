// 모달 아래의 이동 버튼. 내 피부 → 필요 성분 → 루틴 만들기 순서로 이어 준다. 각 모달은 따로 열리고 닫히며, 여기서는 닫고 다음 것을 연다.
export default function ModalNav({ prev, next, onGo, onClose, done }) {
  return (
    <div className="modal-nav">
      <span>{prev && <button type="button" className="small" onClick={() => onGo(prev.key)}>← {prev.label}</button>}</span>
      <span className="modal-nav-right">
        {next && <button type="button" onClick={() => onGo(next.key)}>다음: {next.label} →</button>}
        {!next && <button type="button" onClick={onClose}>{done || "닫기"}</button>}
      </span>
    </div>
  );
}
