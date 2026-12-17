// 화면에 쓰는 이름과 작은 표시 함수. 코드 값은 server.py가 보내는 값과 같다.

export const CATEGORIES = {
  cleanser: "클렌저", toner: "토너", serum: "세럼", treatment: "약국템", moisturizer: "보습", sunscreen: "선크림",
};
export const SLOTS = ["AM", "PM"];
export const DAY_LETTERS = ["M", "T", "W", "T", "F", "S", "S"];
export const DAY_NAMES = ["월요일", "화요일", "수요일", "목요일", "금요일", "토요일", "일요일"];
export const SLOT_NAMES = { AM: "아침", PM: "저녁" };
export const KIND_NAMES = { active: "활성 성분 쓰는 때", recovery: "회복 루틴", basic: "기본 루틴", empty: "쓰는 제품 없음" };
export const SEVERITY = { avoid: "같은 날 금지", caution: "같은 때 주의" };
export const UNKNOWN_FAMILY = "미확인";
export const SENSITIVE = "sensitive";
export const DEFAULT_DISCLAIMER = "의료 조언이 아닙니다. 지금 들어 있는 제품과 규칙은 모두 검증 전의 목업 데이터입니다.";

export const percentText = (ingredient) =>
  ingredient.percent == null ? ingredient.name : `${ingredient.name} ${ingredient.percent}%`;
export const effectsOf = (product) => [...new Set(product.ingredients.flatMap((i) => i.effects))];
export const won = (amount) => `${Math.round(amount).toLocaleString("ko-KR")}원`;
export const normalize = (text) => String(text || "").toLowerCase().replace(/[\s\-_·()]/g, "");
