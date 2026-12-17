// 내가 쓰는 화장품(팝업): 넣은 제품 목록, 브랜드·제품명·성분으로 찾기, 사진 올리기, 직접 등록.
import { useState } from "react";
import { api, uploadPhoto } from "./api.js";
import { CATEGORIES, MATCH_NAMES, productLabel, searchProducts } from "./labels.js";

// kind는 찾기 결과가 왜 걸렸는지(이름 일치, 이름에 포함, 브랜드, 성분). 이름이 그대로 맞은 것은 진하게 보인다.
function ProductLine({ product, kind }) {
  return (
    <div>
      <div className="name">{productLabel(product)}</div>
      <div className="muted small">
        {CATEGORIES[product.category]}
        {product.manufacturer && ` · 제조 ${product.manufacturer}`}
        {kind && <> <span className={`chip${kind === "exact" ? " effect" : ""}`}>{MATCH_NAMES[kind]}</span></>}
      </div>
    </div>
  );
}

export default function ProductsSection({ products, owned, onOwned, onRegistered }) {
  const [query, setQuery] = useState("");
  const [photo, setPhoto] = useState(null);           // 올린 사진 {photo, url, message}
  const [photoNote, setPhotoNote] = useState("");
  const [registerOpen, setRegisterOpen] = useState(false);
  const [registerNote, setRegisterNote] = useState("");

  const mine = products.filter((p) => owned.includes(p.id));
  const shown = searchProducts(products, query);
  const searching = query.trim() !== "";
  const hasExact = shown.some((hit) => hit.kind === "exact");

  async function choosePhoto(event) {
    const file = event.target.files[0];
    event.target.value = "";
    if (!file) return;
    try {
      const result = await uploadPhoto(file);
      setPhoto(result);
      setPhotoNote(result.message);
      setRegisterOpen(true);
    } catch (error) {
      setPhotoNote(`사진을 올리지 못했습니다: ${error.message}`);
    }
  }

  async function register(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const fields = Object.fromEntries(new FormData(form));
    try {
      const result = await api("POST", "/api/products", { ...fields, photo: photo?.photo ?? null });
      form.reset();
      setPhoto(null);
      setPhotoNote("");
      setRegisterNote(result.unknown.length
        ? `등록했습니다. DB에 없는 성분 ${result.unknown.length}개(${result.unknown.join(", ")})는 효과를 모르는 성분으로 둡니다.`
        : "등록했습니다.");
      onRegistered(result.product);
    } catch (error) {
      if (error.status === 409 && error.data?.productId) {
        // 같은 브랜드와 제품명이 이미 있다. 새로 만들지 않고 그 제품을 넣는다.
        onOwned(error.data.productId, true);
        setRegisterNote(`${error.message} 새로 만들지 않고 그 제품을 내 화장품에 넣었습니다.`);
      } else {
        setRegisterNote(`등록하지 못했습니다: ${error.message}`);
      }
    }
  }

  return (
    <div className="panel">
      <h3 className="first">넣은 화장품 <span className="muted small">{mine.length}개</span></h3>
      <div className="owned">
        {mine.length === 0 && <p className="muted">아직 넣은 화장품이 없습니다. 찾거나 사진을 올려 넣어 주세요.</p>}
        {mine.map((p) => (
          <div key={p.id} className="owned-item">
            {p.photo && <img className="thumb" src={p.photo} alt="" />}
            <ProductLine product={p} />
            <button type="button" className="icon" aria-label={`${productLabel(p)} 빼기`} onClick={() => onOwned(p.id, false)}>✕</button>
          </div>
        ))}
      </div>

      <div className="add-grid">
        <div>
          <h3>제품명으로 찾기</h3>
          <input type="search" className="field" value={query} onChange={(e) => setQuery(e.target.value)}
            placeholder="제품명을 그대로 적어 주세요. 예: 샘플더마 레티놀 0.3% 세럼" aria-label="제품 찾기" />
          <div className="catalog">
            {searching && shown.length > 0 && !hasExact && (
              <p className="muted small">이름이 정확히 같은 제품은 없습니다. 비슷한 제품을 보여 드립니다.</p>
            )}
            {shown.length === 0 && <p className="muted small">찾는 제품이 없습니다. 오른쪽 '직접 등록'으로 넣을 수 있습니다.</p>}
            {shown.map(({ product: p, kind }) => {
              const have = owned.includes(p.id);
              return (
                <div key={p.id} className="catalog-row">
                  <ProductLine product={p} kind={kind} />
                  <button type="button" className={`small${have ? " on" : ""}`} onClick={() => onOwned(p.id, !have)}>
                    {have ? "넣음" : "넣기"}
                  </button>
                </div>
              );
            })}
          </div>
        </div>

        <div>
          <h3>사진으로 올리기</h3>
          <label className="upload">
            <input type="file" accept="image/png,image/jpeg,image/webp" onChange={choosePhoto} />
            <span>제품 사진 고르기</span>
          </label>
          {photo && <img className="photo-preview" src={photo.url} alt="올린 제품 사진" />}
          {photoNote && <p className="muted small">{photoNote}</p>}
          <details className="register" open={registerOpen} onToggle={(e) => setRegisterOpen(e.currentTarget.open)}>
            <summary>목록에 없는 제품 직접 등록</summary>
            <form onSubmit={register}>
              <label>브랜드<input className="field" name="brand" required maxLength={80} /></label>
              <label>제품명<input className="field" name="name" required maxLength={80} /></label>
              <label>제조사 <span className="muted small">(선택. 포장의 '제조업자'. 예: 코스맥스)</span>
                <input className="field" name="manufacturer" maxLength={80} />
              </label>
              <label>종류
                <select className="field" name="category">
                  {Object.entries(CATEGORIES).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
                </select>
              </label>
              <label>전성분
                <textarea className="field" name="ingredients" rows={4} required
                  placeholder="정제수, 나이아신아마이드 10%, 글리세린, ..." />
              </label>
              <button type="submit">등록하고 내 화장품에 넣기</button>
            </form>
            {registerNote && <p className="muted small">{registerNote}</p>}
          </details>
        </div>
      </div>
    </div>
  );
}
