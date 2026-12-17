# Skinary

내가 쓰는 화장품의 성분과 함량을 정리하고, 같이 쓰면 안 되는 조합을 피해 한 주 아침·저녁 스킨케어 루틴을 짜 주는 로컬 앱입니다.
피부 고민이 있는 20대 초반, 자기관리를 시작하려는 사용자가 "이거 같이 써도 돼?", "성분이 뭐야?", "얼마나 자주 써?", "내 고민엔 뭘 써야 해?"를 한 화면에서 확인하는 것이 목표입니다.

> 의료 조언이 아닙니다. 지금 들어 있는 제품, 함량, 가격, 평점, 후기 수, 성분 계열 값, 겹침 규칙은 모두 검증 전의 목업 데이터입니다.

## 실행

Python 3.10 이상, Node.js 20 이상, PostgreSQL(지금은 AWS RDS)이 필요합니다.

```sh
pip install -r requirements.txt     # psycopg
python migrate.py                   # 표를 만들고 바꿉니다. 비어 있으면 목업 데이터를 넣습니다
cd web && npm install && npm run build && cd ..   # 화면 빌드(web/dist)
python server.py                    # API와 화면 http://127.0.0.1:8800
cd web && npm run dev               # 화면을 고칠 때 http://127.0.0.1:5173 (고치면 바로 바뀝니다)
python -m unittest discover tests   # 테스트
```

화면은 `web/`의 React(Vite) 앱입니다. API 서버가 빌드한 화면(`web/dist`)을 내고, 빌드가 없으면 화면 주소에 `503`과 빌드 방법을 답합니다.
개발 서버(5173)는 `/api`와 `/uploads` 요청을 API 서버로 넘깁니다.

설정은 `.env`에서 읽습니다. 값과 뜻은 `.env.example`을 보세요. DB 비밀번호는 `.env`에만 적고 커밋하지 않습니다.

## DB와 마이그레이션

- DB는 PostgreSQL입니다. 앱 표는 `app` 스키마에 있습니다. 서버는 연결 묶음(pool)으로 요청마다 연결을 빌려 씁니다.
- 표를 만들고 바꾸는 일은 `migrations/`의 번호 붙은 SQL 파일(`NNNN_설명.sql`)로만 합니다. `python migrate.py`가 적용하지 않은 파일을 번호 순서대로 하나씩 트랜잭션으로 적용하고, 기록을 `public.schema_migrations`에 남깁니다. `--status`는 적용한 것과 남은 것만 보여 줍니다.
- 적용한 파일은 고치지 않습니다. 바꿀 것은 다음 번호의 새 파일로 만듭니다. 적용한 파일의 내용이 바뀌면 `migrate.py`와 서버가 멈춥니다.
- 적용하지 않은 마이그레이션이 있으면 서버가 켜지지 않습니다.
- 운영 DB에 새 마이그레이션을 적용하기 전에는 RDS 스냅샷을 먼저 만듭니다.
- 테스트는 같은 DB 서버에 임시 데이터베이스(`skinary_test_무작위`)를 만들어 마이그레이션을 적용하고, 끝나면 지웁니다. 앱이 쓰는 데이터베이스(`SKINARY_DB_NAME`)에는 손대지 않습니다. 계정에 데이터베이스를 만들 권한(CREATEDB)이 있어야 합니다.

## 화면

| 자리 | 하는 일 |
|---|---|
| 위 | 한 주 달력. 요일마다 해(아침)와 달(저녁) 칸이 있고, 진한 칸은 활성 성분을 쓰는 때, 연한 칸은 기본 루틴입니다. 저녁 칸 아래에 쓰는 성분이나 "회복"이 나옵니다 |
| 고른 때 | 칸을 누르면 그때 바르는 순서, 활성 성분 함량, 같은 날·같은 때 쓰면 안 되는 제품이 나옵니다 |
| 1 내 피부 | 피부 타입(수부지, 건성, 지성, 민감성)과 피부 고민(여러 개) |
| 2 내 화장품 | 브랜드·제품명·성분으로 찾아 넣기, 사진 올리기, 목록에 없는 제품 직접 등록(전성분 붙여 넣기) |
| 3 성분과 효과 | 내 루틴이 하는 일(효과별 제품 수), 제품마다 활성 성분 함량과 효과 |
| 4 주의 조합과 회복 | 같은 날 금지·같은 때 주의 조합, 성분 중복, 회복 밤, 제품별 사용법 |
| 5 고민별 추천 | 고민 → 필요한 성분 → 추천 제품. 평균적으로 좋은순, 고함량순, 가성비순, 리뷰 평점순, 후기 많은순으로 정렬하고 바로 루틴에 넣습니다 |

고른 값은 브라우저(localStorage)에 남습니다. 사진은 저장만 하고 성분은 읽지 않습니다. 성분은 직접 등록할 때 적습니다.

## 루틴을 만드는 방법

판단은 모두 DB의 규칙으로 합니다. AI를 부르지 않습니다. 코드는 `planner.py`에 있습니다.

1. 제품마다 활성 성분 계열(레티노이드, AHA, BHA, PHA, 과산화벤조일, 비타민C, 나이아신아마이드)과 자극 단계를 모읍니다.
2. 겹침을 찾습니다.
   - 중복: 같은 계열이 여러 제품에 있습니다. 자극 성분이 겹치면 같은 때에 두지 않습니다.
   - `avoid`: 같은 날 쓰지 않습니다(예: 레티노이드와 AHA).
   - `caution`: 같은 때(아침 또는 저녁)에 겹쳐 바르지 않습니다(예: 비타민C와 AHA).
3. 제품마다 쓰는 때와 횟수를 정합니다. 활성 계열 가운데 가장 엄한 값을 따르고, 피부 타입별 상한으로 더 줄입니다. 목표 횟수가 시작 횟수보다 크면 2주마다 1회씩 늘리라고 안내합니다.
4. 요일에 고르게 배치합니다. 자극이 센 성분(자극 단계 2 이상)을 쓸 때는 피부 타입이 정한 회복 밤(민감성 3, 수부지·건성 2, 지성 1)만큼 그 성분이 없는 밤을 남깁니다.
5. 회복 밤은 센 성분을 쓴 밤 바로 다음 밤부터 고릅니다. 이 밤에는 세안, 보습, 장벽 제품만 씁니다.
6. 클렌저, 토너, 보습, 선크림은 한 때에 하나만 씁니다. 각질 토너를 쓰는 밤에는 수분 토너를 쉽니다.

## 추천하는 방법

코드는 `recommend.py`에 있습니다. 고민마다 필요한 성분(`concern_ingredients`)이 든 제품을 고르고 정렬합니다. 직접 등록한 제품은 가격과 평점이 없어 빠집니다.

| 정렬 | 기준 |
|---|---|
| 평균적으로 좋은순 | 후기 수를 반영한 평점(베이즈 평균). 후기가 적은 제품의 평점은 전체 평균 쪽으로 당깁니다 |
| 고함량순 | 필요한 성분의 함량(%). 함량을 모르는 제품은 뒤로 갑니다 |
| 가성비순 | ml당 가격 |
| 리뷰 평점순 | 평점 |
| 후기 많은순 | 후기 수 |

## 데이터

| 표 | 내용 |
|---|---|
| `families` | 성분 계열. 활성 여부, 자극 단계, 쓰는 때, 시작·상한 주당 횟수 |
| `skin_types`, `skin_limits` | 피부 타입, 회복 밤 수, 타입별 계열 주당 상한 |
| `ingredients`, `ingredient_effects` | 성분 이름, INCI, 계열, 효과 |
| `products`, `product_ingredients` | 제품, 가격, 용량, 평점, 후기 수, 사진, 성분표(순서, 함량) |
| `conflict_rules` | 계열 쌍, 심각도(`avoid`, `caution`), 조언, 근거 |
| `concerns`, `concern_ingredients` | 피부 고민과 필요한 성분, 까닭 |

표는 `app` 스키마에 있고, 정의는 `migrations/0001_app.sql`에 있습니다.
목업 데이터는 `seed.py`에 있습니다. 실제로 쓰기 전에 규칙마다 근거(`source`)를 확인해서 채워야 합니다. 처방약은 다루지 않습니다.

## API

| 요청 | 하는 일 | 응답 |
|---|---|---|
| `GET /api/skin-types` | 피부 타입 | `{"skinTypes": [{"code", "name", "description", "recoveryNights"}]}` |
| `GET /api/concerns` | 피부 고민과 필요한 성분, 정렬 방법 | `{"concerns": [{"code", "name", "ingredients"}], "sorts": [{"code", "name"}]}` |
| `GET /api/products` | 제품과 성분 | `{"products": [{"id", "brand", "name", "category", "price", "volumeMl", "rating", "reviewCount", "custom", "photo", "ingredients": [{"name", "inci", "family", "active", "percent", "effects"}]}]}` |
| `POST /api/products` `{"brand", "name", "category", "ingredients", "photo"}` | 제품 직접 등록. `ingredients`는 전성분 글입니다 | `201 {"product", "unknown"}`. `unknown`은 DB가 효과를 모르는 성분입니다 |
| `POST /api/photos` | 사진 올리기. 본문이 PNG, JPEG, WEBP 파일입니다(5MB까지) | `201 {"photo", "url", "message"}` |
| `POST /api/plan` `{"productIds", "skinType"}` | 겹침, 회복 밤, 한 주 루틴 | `{"duplicates", "conflicts", "usage", "schedule", "recovery", "warnings", "disclaimer"}`. `schedule`은 요일마다 `AM`, `PM`의 `{"kind", "steps"}`입니다 |
| `GET /api/recommendations?concerns=acne,pores&sort=score` | 고민별 추천 | `{"sort", "sortName", "concerns": [{"code", "name", "ingredients", "products", "total"}]}` |

틀린 입력은 `400`, 너무 큰 사진(5MB 초과)이나 JSON 본문(1MB 초과)은 `413`입니다. `productIds`는 60개까지입니다.
예상하지 못한 서버 오류는 서버 기록에 남기고 `500 {"error"}`로 답합니다. 오류 내용은 응답에 넣지 않습니다.
`/api/`와 `/uploads/`가 아닌 주소는 화면 빌드에서 냅니다. 빌드의 `assets/` 파일(이름에 내용 해시가 붙음)과 올린 사진은 오래 캐시하고, `index.html`은 매번 새로 읽습니다.

## 구조

| 파일 | 하는 일 |
|---|---|
| `server.py` | API 서버. 화면 빌드(`web/dist`)와 올린 사진(`uploads/`)도 냅니다. `127.0.0.1`에서만 엽니다 |
| `planner.py` | 겹침 검사, 회복 밤, 한 주 루틴 |
| `recommend.py` | 고민별 추천과 정렬 |
| `db.py` | PostgreSQL 접속, 조회, 목업 데이터 넣기, 제품 직접 등록(전성분 읽기) |
| `migrate.py`, `migrations/` | 마이그레이션 실행기와 번호 붙은 SQL 파일 |
| `seed.py` | 목업 데이터 |
| `web/` | React 화면. `src/App.jsx`가 상태와 흐름을, 나머지 파일이 달력과 각 칸을 맡습니다 |
| `tests/` | 단위 테스트와 API 테스트. `tests/pg.py`가 임시 데이터베이스를 만들고 지웁니다 |

## 다음 단계로 생각해 둔 것

- 검수된 참조 데이터(제품·라벨·처방·근거·위험 규칙)를 담을 `catalog` 스키마 추가.
- 사진에서 성분을 읽는 일과 제품 이름으로 성분을 찾는 일을 AI에게 맡기기. 찾은 성분은 사람이 확인한 뒤 등록합니다.
- `planner.make_plan`과 `recommend.recommend`를 MCP 도구로 감싸 사용자가 쓰는 AI에서 부르게 하기.
