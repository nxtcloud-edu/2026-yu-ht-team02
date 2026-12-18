// 보드 아래의 3D 화장대. 가운데 와 있는 때(요일·아침/저녁)의 루틴 제품이 화장대 위에 놓인다.
// three.js는 무거워서 App이 이 파일을 lazy로 불러온다. 장면 자체는 vanityScene.js에 있다.
import { useEffect, useMemo, useRef, useState } from "react";
import { createVanityScene } from "./vanityScene.js";

const STORAGE_BASE = typeof __STORAGE_BASE_URL__ === "undefined" ? "" : __STORAGE_BASE_URL__;
const prefersReducedMotion = () => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;

// steps: 이때 쓰는 제품 [{id, name, category}] (바르는 순서), products: 카탈로그(용량을 찾는 데 쓴다)
export default function Vanity3D({ steps, products, night, hasPlan }) {
  const box = useRef(null);
  const scene = useRef(null);
  const [failed, setFailed] = useState(false);
  // 같은 제품이 같은 순서면 장면을 다시 건드리지 않는다.
  const key = steps.map((s) => s.id).join(",");
  const items = useMemo(() => {
    const volume = new Map(products.map((p) => [p.id, p.volumeMl]));
    return steps.map((s) => ({ id: s.id, category: s.category, volumeMl: volume.get(s.id) }));
  }, [key, products]);

  useEffect(() => {
    let made;
    try {
      made = createVanityScene(box.current, { baseUrl: STORAGE_BASE, reducedMotion: prefersReducedMotion() });
    } catch {
      setFailed(true);   // WebGL을 쓸 수 없는 브라우저
      return undefined;
    }
    scene.current = made;   // 아래 두 effect가 이어서 제품과 빛을 채운다
    return () => { made.dispose(); scene.current = null; };
  }, []);
  useEffect(() => { scene.current?.setProducts(items); }, [items]);
  useEffect(() => { scene.current?.setNight(night); }, [night]);

  const names = steps.map((s) => s.name).join(", ");
  const note = !hasPlan ? "내 화장품을 고르면 화장대 위에 놓여요" : steps.length === 0 ? "이때 쓰는 제품이 없어요" : "";
  return (
    <section className="vanity" aria-label="화장대 3D">
      {failed
        ? <p className="vanity-note">이 브라우저에서는 3D 화장대를 그릴 수 없어요.</p>
        : <div ref={box} className="vanity-canvas" role="img"
            aria-label={steps.length ? `화장대 위의 제품: ${names}` : "비어 있는 화장대"} />}
      {!failed && note && <p className="vanity-note" aria-live="polite">{note}</p>}
    </section>
  );
}
