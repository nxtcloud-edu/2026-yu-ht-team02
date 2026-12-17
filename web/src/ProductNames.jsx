// 제품 번호로 "브랜드 제품명"을 찾는다. 루틴 응답은 제품 번호를 함께 주므로, 보드·상세·주의 조합 어디서나 같은 이름으로 보인다.
import { createContext, useContext, useMemo } from "react";
import { productLabel } from "./labels.js";

const Names = createContext((id, fallback = "") => fallback);

export function ProductNames({ products, children }) {
  const labelOf = useMemo(() => {
    const labels = new Map(products.map((p) => [p.id, productLabel(p)]));
    return (id, fallback = "") => labels.get(id) ?? fallback;
  }, [products]);
  return <Names.Provider value={labelOf}>{children}</Names.Provider>;
}

// 사용: const label = useLabel(); label(제품 번호, 응답에 있던 제품명)
export const useLabel = () => useContext(Names);
