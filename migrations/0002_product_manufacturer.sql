-- 제품에 제조사를 적는다. 브랜드(판매하는 이름)와 제조사(실제로 만든 회사)는 다를 수 있다. 예: 브랜드 A, 제조사 코스맥스.
-- 기존 제품은 값을 모르므로 비워 둔다(NULL). 빈 글자는 받지 않는다.
SET LOCAL search_path TO app;

ALTER TABLE products
  ADD COLUMN manufacturer text CHECK (manufacturer IS NULL OR length(trim(manufacturer)) BETWEEN 1 AND 80);
CREATE INDEX products_manufacturer_idx ON products (manufacturer);
