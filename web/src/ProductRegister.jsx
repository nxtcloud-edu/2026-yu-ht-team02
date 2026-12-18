// 목록에 없는 제품 직접 등록. 루틴 만들기의 단계(종류)에서 열리므로 종류는 그 단계로 정해져 있다.
// 사진 첨부 버튼은 폼 안에 있다. 사진은 고르는 즉시 올라가고, 등록할 때 파일 이름만 보낸다.
import { useState } from "react";
import { api, uploadPhoto } from "./api.js";
export default function ProductRegister({ category, categoryName, onRegistered, onCancel }) {
  const [photo, setPhoto] = useState(null);   // 올린 사진 {photo, url, message}
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  async function choosePhoto(event) {
    const file = event.target.files[0];
    event.target.value = "";
    if (!file) return;
    try {
      const result = await uploadPhoto(file);
      setPhoto(result);
      setNote(result.message);
    } catch (error) {
      setNote(`사진을 올리지 못했어요: ${error.message}`);
    }
  }
  async function register(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const fields = Object.fromEntries(new FormData(form));
    setBusy(true);
    try {
      const result = await api("POST", "/api/products", { ...fields, category, photo: photo?.photo ?? null });
      onRegistered(result.product, result.unknown);
    } catch (error) {
      if (error.status === 409 && error.data?.productId) {
        // 같은 브랜드와 제품명이 이미 있다. 새로 만들지 않고 그 제품을 쓴다.
        onRegistered(null, [], error.data.productId);
      } else {
        setNote(`등록하지 못했어요: ${error.message}`);
        setBusy(false);
      }
    }
  }
  return (
    <form className="register-form" onSubmit={register}>
      <p className="muted small">{categoryName} 제품을 전성분과 함께 등록해요. 등록하면 이 단계에 바로 들어가요.</p>
      <div className="form-row">
        <label>브랜드<input className="field" name="brand" required maxLength={80} /></label>
        <label>제품명<input className="field" name="name" required maxLength={80} /></label>
      </div>
      <label>제조사 <span className="muted small">(선택. 포장의 '제조업자'. 예: 코스맥스)</span>
        <input className="field" name="manufacturer" maxLength={80} />
      </label>
      <div className="photo-field">
        <label className="upload">
          <input type="file" accept="image/png,image/jpeg,image/webp" onChange={choosePhoto} />
          <span>{photo ? "사진 바꾸기" : "사진 첨부"}</span>
        </label>
        {photo && <img className="photo-preview" src={photo.url} alt="올린 제품 사진" />}
      </div>
      {note && <p className="muted small">{note}</p>}
      <label>전성분
        <textarea className="field" name="ingredients" rows={4} required placeholder="정제수, 나이아신아마이드 10%, 글리세린, ..." />
      </label>
      <div className="form-actions">
        <button type="submit" disabled={busy}>등록하고 넣기</button>
        <button type="button" className="small" onClick={onCancel}>취소</button>
      </div>
    </form>
  );
}
