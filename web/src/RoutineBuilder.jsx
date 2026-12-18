// 내 루틴 만들기 화면. 사이드바의 "내 루틴"을 누르면 보드 자리에 열린다(#routine).
// 순서: 1 피부 타입 → 2 화장품 고르기 → 3 제품마다 언제·주 몇 회 쓸지(기본은 앱의 권장값) → 4 한 주 미리보기와 주의 조합.
// 고치는 동안은 이 화면 안의 초안만 바뀐다. "이 루틴으로 저장"을 눌러야 보드와 다른 메뉴에 반영된다.
import { useEffect, useState } from "react";
import { api } from "./api.js";
import { CATEGORIES, DAY_NAMES, KIND_NAMES, SEVERITY, SLOT_NAMES, SLOTS, percentText, productLabel, searchProducts } from "./labels.js";

const ORDER = Object.keys(CATEGORIES);   // 바르는 순서대로 제품을 늘어놓는다
const TIMES = { "": null, AM: ["AM"], PM: ["PM"], BOTH: ["AM", "PM"] };
const TIME_NAMES = { AM: "아침", PM: "저녁", BOTH: "아침·저녁" };
const timeKey = (slots) => (slots?.length === 2 ? "BOTH" : slots?.[0] || "");

function Step({ number, title, children, aside }) {
  return (
    <section className="routine-step">
      <div className="routine-step-head">
        <h2><span className="routine-num">{number}</span>{title}</h2>
        {aside}
      </div>
      {children}
    </section>
  );
}

export default function RoutineBuilder({ catalog, choice, onSave, onCancel }) {
  const [skinType, setSkinType] = useState(choice.skinType);
  const [picked, setPicked] = useState(choice.owned);
  const [overrides, setOverrides] = useState(choice.overrides || {});
  const [query, setQuery] = useState("");
  const [plan, setPlan] = useState(null);
  const [error, setError] = useState("");

  const byId = new Map(catalog.products.map((p) => [p.id, p]));
  const chosen = picked.map((id) => byId.get(id)).filter(Boolean)
    .sort((a, b) => ORDER.indexOf(a.category) - ORDER.indexOf(b.category));
  // 찾지 않을 때는 고른 제품을 맨 위에 둔다. 찾을 때는 이름이 맞는 순서를 그대로 쓴다.
  const shown = query.trim()
    ? searchProducts(catalog.products, query)
    : [...searchProducts(catalog.products, "")].sort((a, b) => picked.includes(b.product.id) - picked.includes(a.product.id));
  const usage = new Map((plan?.usage || []).map((u) => [u.id, u]));
  const changed = skinType !== choice.skinType || JSON.stringify(picked) !== JSON.stringify(choice.owned)
    || JSON.stringify(overrides) !== JSON.stringify(choice.overrides || {});

  // 초안이 바뀔 때마다 미리보기를 다시 받는다. 늦게 온 옛 응답은 버린다.
  useEffect(() => {
    if (!picked.length) { setPlan(null); setError(""); return; }
    let current = true;
    api("POST", "/api/plan", { productIds: picked, skinType, overrides })
      .then((result) => { if (current) { setPlan(result); setError(""); } })
      .catch((e) => { if (current) { setPlan(null); setError(e.message); } });
    return () => { current = false; };
  }, [picked, skinType, overrides]);

  const toggle = (id) => {
    if (picked.includes(id)) {
      setPicked(picked.filter((x) => x !== id));
      setOverrides(({ [id]: _, ...rest }) => rest);
    } else {
      setPicked([...picked, id]);
    }
  };

  // 비운 칸(권장)은 지워서, 권장값이 바뀌면 그대로 따라가게 한다.
  const setChoiceOf = (id, field, value) => setOverrides((all) => {
    const next = { ...(all[id] || {}), [field]: value };
    if (next[field] == null) delete next[field];
    const { [id]: _, ...rest } = all;
    return Object.keys(next).length ? { ...rest, [id]: next } : rest;
  });

  // 같은 두 제품에 규칙이 여럿 걸리면(예: 레티노이드-AHA, 레티노이드-BHA) 한 줄로 합친다. 더 엄한 쪽을 앞에 쓴다.
  const pairs = new Map();
  for (const c of plan?.conflicts || []) {
    const key = [...c.products].sort((a, b) => a - b).join("-");
    const seen = pairs.get(key);
    if (!seen) pairs.set(key, { ...c, advices: [c.advice] });
    else {
      if (c.severity === "avoid") seen.severity = "avoid";
      if (!seen.advices.includes(c.advice)) seen.advices.push(c.advice);
    }
  }
  const name = (id, fallback) => productLabel(byId.get(id) || { name: fallback });
  const warnings = [...[...pairs.values()].map((c) => ({ tone: c.severity, tag: SEVERITY[c.severity],
    text: `${name(c.products[0], c.names[0])} + ${name(c.products[1], c.names[1])}: ${c.advices.join(" ")}` })),
  ...(plan?.warnings || []).map((w) => ({ tone: "caution", tag: "확인", text: w }))];

  return (
    <div className="routine">
      <header className="routine-head">
        <div>
          <p className="eyebrow">MY ROUTINE</p>
          <h1>내 루틴 만들기</h1>
          <p className="muted">쓰는 화장품을 고르고, 언제 얼마나 쓸지 정하면 한 주 루틴을 짜 드립니다. 비워 둔 칸은 권장값을 씁니다.</p>
        </div>
        <div className="routine-actions">
          <button type="button" className="small" onClick={onCancel}>{changed ? "저장하지 않고 나가기" : "보드로 돌아가기"}</button>
          <button type="button" disabled={!picked.length || !changed}
            onClick={() => onSave({ skinType, owned: picked, overrides })}>이 루틴으로 저장</button>
        </div>
      </header>

      <div className="routine-grid">
        <div className="routine-col">
          <Step number="1" title="피부 타입">
            <div className="pills" role="group" aria-label="피부 타입">
              {catalog.skinTypes.map((t) => (
                <button key={t.code} type="button" className={`pill${t.code === skinType ? " on" : ""}`}
                  aria-pressed={t.code === skinType} onClick={() => setSkinType(t.code)}>{t.name}</button>
              ))}
            </div>
          </Step>

          <Step number="2" title="화장품 고르기" aside={<span className="muted small">{picked.length}개 고름</span>}>
            <input type="search" className="field" value={query} onChange={(e) => setQuery(e.target.value)}
              placeholder="제품명을 그대로 적어 주세요. 예: 더마팩토리 레티날" aria-label="화장품 찾기" />
            <div className="catalog routine-catalog">
              {shown.length === 0 && <p className="muted small">찾는 제품이 없습니다. '내 화장품' 메뉴의 직접 등록으로 넣을 수 있습니다.</p>}
              {shown.map(({ product: p }) => {
                const have = picked.includes(p.id);
                return (
                  <label key={p.id} className={`catalog-row pick${have ? " on" : ""}`}>
                    <input type="checkbox" checked={have} onChange={() => toggle(p.id)} />
                    <span className="pick-text">
                      <span className="name">{productLabel(p)}</span>
                      <span className="muted small">{CATEGORIES[p.category]}
                        {p.ingredients.some((i) => i.active) && ` · ${p.ingredients.filter((i) => i.active).map(percentText).join(", ")}`}
                      </span>
                    </span>
                  </label>
                );
              })}
            </div>
          </Step>
        </div>

        <div className="routine-col">
          <Step number="3" title="언제, 주 몇 회">
            {!chosen.length && <p className="muted">왼쪽에서 쓰는 화장품을 고르면 여기에 바르는 순서대로 나옵니다.</p>}
            {chosen.length > 0 && (
              <div className="usage">
                {chosen.map((p) => {
                  const u = usage.get(p.id);
                  const mine = overrides[p.id] || {};
                  const suggestedTime = u ? TIME_NAMES[timeKey(u.suggested.slots)] : "";
                  const suggestedCount = u ? (u.suggested.perWeek >= 7 ? "매일" : `주 ${u.suggested.perWeek}회`) : "";
                  return (
                    <div key={p.id} className="usage-item routine-row">
                      <div className="routine-row-name">
                        <b>{productLabel(p)}</b>
                        <span className="muted small">{CATEGORIES[p.category]}{u?.days.length ? ` · ${u.days.join("·")}` : ""}</span>
                      </div>
                      <select className="field" aria-label={`${productLabel(p)} 쓰는 때`} value={timeKey(mine.slots)}
                        onChange={(e) => setChoiceOf(p.id, "slots", TIMES[e.target.value])}>
                        <option value="">권장{suggestedTime && ` (${suggestedTime})`}</option>
                        {Object.entries(TIME_NAMES).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
                      </select>
                      <select className="field" aria-label={`${productLabel(p)} 주 횟수`} value={mine.perWeek ?? ""}
                        onChange={(e) => setChoiceOf(p.id, "perWeek", e.target.value ? Number(e.target.value) : null)}>
                        <option value="">권장{suggestedCount && ` (${suggestedCount})`}</option>
                        {[1, 2, 3, 4, 5, 6, 7].map((n) => <option key={n} value={n}>{n === 7 ? "매일" : `주 ${n}회`}</option>)}
                      </select>
                      <button type="button" className="icon" aria-label={`${productLabel(p)} 빼기`} onClick={() => toggle(p.id)}>✕</button>
                    </div>
                  );
                })}
              </div>
            )}
          </Step>

          <Step number="4" title="한 주 미리보기"
            aside={plan && <span className="muted small">회복 밤 {plan.recovery.days.length}일{plan.recovery.days.length ? ` (${plan.recovery.days.join("·")})` : ""}</span>}>
            {error && <p className="notice avoid">루틴을 만들지 못했습니다: {error}</p>}
            {!plan && !error && <p className="muted">화장품을 고르면 미리보기가 나옵니다.</p>}
            {plan && (
              <>
                <div className="week-table-wrap">
                  <table className="week-table">
                    <thead>
                      <tr><th scope="col" /> {DAY_NAMES.map((d) => <th key={d} scope="col">{d.slice(0, 1)}</th>)}</tr>
                    </thead>
                    <tbody>
                      {SLOTS.map((slot) => (
                        <tr key={slot}>
                          <th scope="row">{SLOT_NAMES[slot]}</th>
                          {plan.schedule.map((row) => {
                            const cell = row[slot];
                            return (
                              <td key={row.day} className={`wt ${slot === "AM" ? "sun" : "moon"} ${cell.kind}`}
                                title={`${row.day}요일 ${SLOT_NAMES[slot]} · ${KIND_NAMES[cell.kind]}`}>
                                {/* 칸이 좁아 제품명만 쓰고, 마우스를 올리면 "브랜드 제품명"을 보인다. */}
                                {cell.steps.map((s) => (
                                  <span key={s.id} className={`wt-item${s.actives.length ? " active" : ""}`}
                                    title={productLabel(byId.get(s.id) || s)}>
                                    {s.name}
                                  </span>
                                ))}
                              </td>
                            );
                          })}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <div className="notices routine-notices">
                  {warnings.map((w, i) => (
                    <div key={i} className={`notice ${w.tone}`}><b><span className="tag">{w.tag}</span>{w.text}</b></div>
                  ))}
                  {!warnings.length && <div className="notice ok"><b>같이 쓰면 안 되는 조합이 없습니다.</b></div>}
                </div>
              </>
            )}
          </Step>
        </div>
      </div>
      <p className="disclaimer">{plan?.disclaimer || "의료 조언이 아닙니다."}</p>
    </div>
  );
}
