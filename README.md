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
cd web && npm test                  # 화면의 제품 이름 표시와 찾기 테스트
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

화면 전체는 스크롤하지 않습니다. 가운데 보드만 좌우로(월 아침 → 월 저녁 → 화 아침 … 일 저녁, 14열) 스크롤하고, 칸이 길면 위아래로도 스크롤합니다. 왼쪽 메뉴는 세 개(내 피부 → 필요 성분 → 루틴 만들기)이고, 각각 따로 열리는 모달입니다.

| 자리 | 하는 일 |
|---|---|
| 가운데 보드 | 아침과 저녁이 따로 열이라 한 주가 14개 열입니다. 열마다 칸 하나에 바르는 순서와 활성 성분 함량이 바로 보입니다. 같은 요일의 아침·저녁 열은 가깝게 붙어 있습니다. 가운데에 온 열은 또렷하고 먼 열은 흐립니다. 그때 함께 쓰게 된 주의 조합은 칸에 표시합니다 |
| 위 머리글 | 보드 가운데 열의 요일과 때(아침·저녁)를 큰 글씨로 보입니다. 가운데 열이 저녁이면 배경이 라벤더로 바뀝니다. 오른쪽은 고른 제품 수, 같은 날 금지·같은 때 주의 조합 수, 회복 밤 수입니다 |
| 작은 한 주 달력 | 해(아침)·달(저녁) 칸. 진한 칸은 활성 성분을 쓰는 때, 연한 칸은 기본 루틴입니다. 저녁 칸 아래에 쓰는 성분이나 "회복"이 나옵니다. 해·달 칸을 하나씩 누르면 보드가 그 요일의 아침·저녁 열로 가고(고른 칸은 테두리), 요일 글자를 누르면 보고 있는 때는 그대로 요일만 옮깁니다. 양옆 화살표는 열을 하나씩 넘겨 아침 → 저녁 → 다음 날 아침 순으로 14단계를 가고 끝에서 이어집니다 |
| 칸 팝업 | 보드 칸을 누르면 그때 바르는 순서, 활성 성분 함량, 같은 날·같은 때 쓰면 안 되는 제품과 그 제품을 쓰는 요일이 나옵니다 |
| 모달 · 내 피부 | 피부 타입(수부지, 건성, 지성, 민감성)과 피부 고민(여러 개). 아래 버튼으로 다음 모달(필요 성분)을 엽니다 |
| 모달 · 필요 성분 | 고른 고민에 필요한 성분을 DB의 성분에서 고릅니다. 성분마다 "…에 좋아요" 설명과 이유가 붙고, 고민에 필요한 성분은 위에, 그 밖의 효과 있는 성분은 접어 둔 목록에 있습니다. 고른 성분은 루틴 만들기의 추천에 쓰입니다 |
| 모달 · 루틴 만들기 | ① 세안 → 토너 → 에센스·세럼 → 트리트먼트 → 보습 → 자외선 차단 단계마다 제품을 고릅니다(찾기, 사진·가격·용량·평점 표시, 목록에 없으면 그 자리에서 직접 등록. 사진 첨부 버튼은 등록 폼 안). 하나를 고르면 비어 있는 단계에 어울리는 제품이 AI로 추천됩니다. ② 고른 제품끼리 같이 쓰면 위험하거나 주의할 조합을 AI와 DB 겹침 규칙으로 알립니다. ③ 한 주 사용법(성분 중복, 배치 경고, 회복 밤, 제품별 사용법). **고른 단계별 제품이 곧 한 주 보드의 기준**입니다 |

메뉴는 왼쪽(좁은 화면에서는 아래) 버튼 줄에 있고, 모달 아래의 이동 버튼으로 앞뒤 모달을 엽니다(탭은 없습니다). 움직임을 줄이는 설정(prefers-reduced-motion)을 켜면 애니메이션을 끕니다.

고른 값(피부 타입, 고민, 필요 성분, 단계별 제품)은 브라우저(localStorage)에 남습니다. 예전에 저장한 "내 화장품" 목록은 처음 열 때 종류별로 한 개씩 단계로 옮겨집니다. 사진은 저장만 하고 성분은 읽지 않습니다. 성분은 직접 등록할 때 적습니다.

## 루틴을 만드는 방법

판단은 모두 DB의 규칙으로 합니다. AI를 부르지 않습니다. 코드는 `planner.py`에 있습니다.

성분표가 아직 없는 제품은 제품명에 적힌 성분 이름만 보고 성분을 추정합니다(`infer.py`). 예: "레티날 300ppm 크림"은 레티날 0.03%, "아하/바하 토너"는 AHA·BHA로 봅니다. 추정한 성분은 화면에 "(추정)"으로 표시하고, 제품명에서 아무 성분도 찾지 못한 제품은 "성분을 알 수 없는 제품"으로 경고합니다. 모르는 것을 안전하다고 보지 않습니다. 성분표가 들어온 제품은 추정하지 않고 성분표를 씁니다.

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

코드는 `recommend.py`에 있습니다. 고민마다 필요한 성분(`concern_ingredients`)이 든 제품을 고르고 정렬합니다. 직접 등록한 제품은 가격과 평점이 없어 빠집니다. 이 추천은 지금 화면에서는 쓰지 않습니다(루틴 만들기의 추천은 `routine.py`). API(`GET /api/recommendations`)는 남겨 두었습니다.

| 정렬 | 기준 |
|---|---|
| 평균적으로 좋은순 | 후기 수를 반영한 평점(베이즈 평균). 후기가 적은 제품의 평점은 전체 평균 쪽으로 당깁니다. 후기 수를 모르는(0) 제품은 평점을 그대로 씁니다 |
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
| `products`, `product_ingredients` | 제품, 브랜드, 제조사(실제로 만든 회사, 모르면 비움), 가격, 용량, 평점, 후기 수, 사진, 성분표(순서, 함량) |
| `conflict_rules` | 계열 쌍, 심각도(`avoid`, `caution`), 조언, 근거 |
| `concerns`, `concern_ingredients` | 피부 고민과 필요한 성분, 까닭 |

표는 `app` 스키마에 있고, 정의는 `migrations/`의 파일을 번호 순서로 적용한 결과입니다(`0001_app.sql`, `0002_product_manufacturer.sql`).
목업 데이터는 `seed.py`에 있습니다. 실제로 쓰기 전에 규칙마다 근거(`source`)를 확인해서 채워야 합니다. 처방약은 다루지 않습니다.

## API

| 요청 | 하는 일 | 응답 |
|---|---|---|
| `GET /api/skin-types` | 피부 타입 | `{"skinTypes": [{"code", "name", "description", "recoveryNights"}]}` |
| `GET /api/concerns` | 피부 고민과 필요한 성분, 정렬 방법 | `{"concerns": [{"code", "name", "ingredients"}], "sorts": [{"code", "name"}]}` |
| `GET /api/products` | 제품과 성분 | `{"products": [{"id", "brand", "name", "manufacturer", "category", "price", "volumeMl", "rating", "reviewCount", "custom", "photo", "ingredients": [{"name", "inci", "family", "active", "percent", "effects"}]}]}` |
| `POST /api/products` `{"brand", "name", "manufacturer", "category", "ingredients", "photo"}` | 제품 직접 등록. `ingredients`는 전성분 글입니다. `manufacturer`(제조사)는 적지 않아도 됩니다. 같은 브랜드와 제품명(띄어쓰기·대소문자 무시)이 이미 있으면 새로 만들지 않습니다 | `201 {"product", "unknown"}`. `unknown`은 DB가 효과를 모르는 성분입니다. 이미 있으면 `409 {"error", "productId"}`로 그 제품 번호를 알려 줍니다 |
| `POST /api/photos` | 사진 올리기. 본문이 PNG, JPEG, WEBP 파일입니다(5MB까지) | `201 {"photo", "url", "message"}` |
| `POST /api/plan` `{"productIds", "skinType", "overrides"}` | 겹침, 회복 밤, 한 주 루틴. `overrides`(생략 가능)는 사용자가 제품마다 정한 `{"제품 번호": {"slots": ["AM", "PM"] 중 일부, "perWeek": 1~7}}`이고, 권장과 다르면 경고를 붙여 그대로 따릅니다. `usage`마다 권장값(`suggested`)과 직접 정했는지(`custom`)가 옵니다 | `{"duplicates", "conflicts", "usage", "schedule", "recovery", "warnings", "disclaimer"}`. `schedule`은 요일마다 `AM`, `PM`의 `{"kind", "steps"}`입니다 |
| `GET /api/ingredients` | DB의 성분과 효과, 그 성분이 필요한 피부 고민(까닭) | `{"ingredients": [{"name", "inci", "family", "active", "effects", "concerns": [{"code", "name", "why"}]}]}` |
| `POST /api/routine/suggest` `{"skinType", "concerns", "ingredients", "steps"}` | 단계별로 고른 제품(`steps`: `{"toner": 제품 번호}`)을 보고 비어 있는 단계의 추천 제품과 위험한 성분 조합을 알림. AI와 DB 겹침 규칙을 합치고, AI를 쓸 수 없으면 규칙만으로 답합니다 | `{"source": "ai"\|"rules", "note", "steps": [{"step", "label", "chosen", "picks": [{"product", "reason", "caution"}]}], "warnings": [{"productIds", "severity", "ingredients", "message", "source"}], "disclaimer"}` |
| `GET /api/recommendations?concerns=acne,pores&sort=score` | 고민별 추천 | `{"sort", "sortName", "concerns": [{"code", "name", "ingredients", "products", "total"}]}` |

틀린 입력은 `400`, 너무 큰 사진(5MB 초과)이나 JSON 본문(1MB 초과)은 `413`입니다. `productIds`는 60개까지입니다.
예상하지 못한 서버 오류는 서버 기록에 남기고 `500 {"error"}`로 답합니다. 오류 내용은 응답에 넣지 않습니다.
`/api/`와 `/uploads/`가 아닌 주소는 화면 빌드에서 냅니다. 빌드의 `assets/` 파일(이름에 내용 해시가 붙음)과 올린 사진은 오래 캐시하고, `index.html`은 매번 새로 읽습니다.

## 구조

| 파일 | 하는 일 |
|---|---|
| `server.py` | API 서버. 화면 빌드(`web/dist`)와 올린 사진(`uploads/`)도 냅니다. `127.0.0.1`에서만 엽니다 |
| `planner.py` | 겹침 검사, 회복 밤, 한 주 루틴 |
| `infer.py` | 성분표가 없는 제품의 성분을 제품명에서 추정 |
| `recommend.py` | 고민별 추천과 정렬 |
| `db.py` | PostgreSQL 접속, 조회, 목업 데이터 넣기, 제품 직접 등록(전성분 읽기) |
| `migrate.py`, `migrations/` | 마이그레이션 실행기와 번호 붙은 SQL 파일 |
| `seed.py` | 목업 데이터 |
| `web/` | React 화면. `src/App.jsx`가 상태와 흐름, `WeekBoard.jsx`가 보드와 스크롤 연동, `StageHead.jsx`가 머리글과 작은 달력, `Sidebar.jsx`·`Popup.jsx`가 메뉴와 모달, `SkinSection.jsx`(내 피부)·`RoutineNeeds.jsx`(필요 성분)·`RoutineSection.jsx`(루틴 만들기)가 모달 내용, `ModalNav.jsx`가 모달 사이 이동 버튼을 맡습니다. `public/fonts/`는 Space Grotesk·Space Mono 글꼴(SIL OFL)입니다 |
| `tests/` | 단위 테스트와 API 테스트. `tests/pg.py`가 임시 데이터베이스를 만들고 지웁니다 |

## 다음 단계로 생각해 둔 것

- 검수된 참조 데이터(제품·라벨·처방·근거·위험 규칙)를 담을 `catalog` 스키마 추가.
- 사진에서 성분을 읽는 일과 제품 이름으로 성분을 찾는 일을 AI에게 맡기기. 찾은 성분은 사람이 확인한 뒤 등록합니다.
- `planner.make_plan`과 `recommend.recommend`를 MCP 도구로 감싸 사용자가 쓰는 AI에서 부르게 하기.
