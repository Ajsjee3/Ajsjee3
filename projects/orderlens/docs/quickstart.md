# 실행 및 코드 안내

## 1. 빠른 실행

저장소의 projects/orderlens 폴더에서 실행합니다. 처음 설치할 때는 패키지 다운로드를 위한 인터넷 연결이 필요합니다. 데모 실행에는 유료 API나 외부 계정이 필요하지 않습니다.

### Linux / macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.lock
python -m scripts.check
```

### Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
.\.venv\Scripts\python.exe -m scripts.check
```

마지막 명령은 코드 검사, 핵심 테스트, 마이그레이션 왕복 검사, 공개 거래 강제 실패·복구, 예제 데이터 생성, API 데모, 문서 검색·제목 가중치·인용 답변 평가, 실제 HTTP 시연을 순서대로 실행합니다. 기존 주문 DB를 덮어쓰지 않고 임시 DB를 사용하며 시연 서버는 자동 종료됩니다.

| 산출물 | 내용 |
|---|---|
| artifacts/demo_report.json | 적재 결과, 재전송 결과, 주문 지표, 근거 문서 |
| artifacts/retrieval_evaluation.json | 10문서·32개 고정 질문의 지표와 질문별 실패 사례 |
| artifacts/retrieval_field_weight_experiment.json | 개발 질문의 제목 가중치 선택과 고정 평가의 채택·미채택 근거 |
| artifacts/grounded_answer_evaluation.json | 인용 계약 무결성, 관련 문서 인용과 실패 사례 |
| artifacts/http_smoke.json | 실제 HTTP 요청과 인증 검사 결과 |
| artifacts/migration_check.json | 네 리비전의 upgrade·downgrade·재upgrade 결과 |
| artifacts/retail_recovery.json | 강제 적재 실패·복구·같은 파일 재실행 결과 |
| artifacts/retail_db_check.json | UCI 전체 정제 행의 DB 적재·재실행 결과 |
| artifacts/retail_query_benchmark.json | 전체 공개 거래의 SQLite 전체 스캔·복합 인덱스 계획 비교 |
| data/demo_batch.json | 중복·오류가 섞인 재현 가능한 합성 주문 309행 |

데모의 기준 시각은 **2026-09-08 00:00 UTC**로 고정됩니다. 처음 적재하면 정상 버전 300개, 중복 5개, 오류 4개가 나옵니다. 최신 주문은 120건이며, 배송 지연 미완료 주문은 40건입니다. 재전송 때 새로 저장되는 주문 버전은 0개입니다. 이 수치는 실제 사업 성과가 아닌 합성 데이터 검증 결과입니다.

### 운영 비서 시작하기

위에서 의존성을 설치한 뒤 Linux·macOS는 `python -m scripts.assistant_demo`, Windows PowerShell은 `.\.venv\Scripts\python.exe -m scripts.assistant_demo`를 실행합니다. [데모 화면](http://127.0.0.1:8017/assistant)을 열고 아래 순서로 확인하세요. 종료는 Ctrl+C입니다.

1. 전체 요약에서 지연 40건을 확인합니다. 첫 5건 아래에서 ‘더 보기’를 선택합니다.
2. 마켓 A를 선택하면 지연 14건이 보입니다. ‘안내문 초안’을 눌러 출고 확인과 운송장 확인의 문구를 비교합니다.
3. 문구를 고친 뒤 필요할 때 복사합니다. 새 질문을 하거나 판매 경로를 바꾸면 수정한 내용은 사라집니다. 고객에게 보내는 기능은 없습니다.

일반 서버에서는 아래 2절에 따라 스키마를 준비하고 예제 주문을 등록합니다. [일반 서버 화면](http://127.0.0.1:8000/assistant)에서 조회용 키를 입력합니다. 페이지에는 키나 저장 주문이 포함되지 않으며 브라우저 저장소에 키를 저장하지 않습니다. 일반 서버는 요청 시각을 사용하고 데모는 시각이 고정됩니다. 판매 경로는 드롭다운에서 선택하며 한 응답은 최대 100건입니다.

```bash
curl http://127.0.0.1:8000/v1/assistant \
  -H "X-API-Key: $ORDERLENS_READ_ONLY_API_KEY" -H 'Content-Type: application/json' \
  -d '{"query":"지연 안내 초안 써줘","source":"market_a","as_of":"2026-09-08T00:00:00Z","limit":2}'
```

위 명령에는 2절에서 설정한 조회 키가 필요합니다. 마켓 A에 해당하는 지연 14건 중 2건을 반환합니다. 기본 `limit`은 5이고, `as_of`를 지정할 때 시간대를 포함하세요. 지원 범위 밖으로 판단하면 `intent=unsupported`이며 숫자는 null, 목록은 비어 있습니다. 조회한 결과 주문이 없을 때는 건수가 0입니다.

브라우저 자동 검사는 Chrome과 버전이 맞는 ChromeDriver가 PATH에 있는 환경에서 실행합니다. 시연과 일반 서버에는 Selenium이 필요하지 않습니다.

```bash
python -m pip install selenium==4.29.0
python -m scripts.check_assistant_ui
```

### 주문 CSV 가져오기

[합성 주문 예제](../data/orders_sample.csv)만 사용하세요. 8017 데모는 조회 전용입니다. 일반 서버를 [2절](#2-api-서버-실행)처럼 127.0.0.1:8000에서 실행하세요. 아래 결과는 빈 DB 기준입니다.

1. [가져오기 화면](http://127.0.0.1:8000/order-import)에서 `data/orders_sample.csv`를 선택하고 적재 키를 입력하세요. 기본 로컬 설정에서는 `orderlens-local-demo-key`를 사용합니다. 두 키를 설정했다면 `ORDERLENS_API_KEY`가 필요합니다.
2. **미리보기**를 누르면 마켓 A의 0007은 신규·중복으로 나뉘고 마켓 B의 0007은 별도 신규입니다. ‘인식한 열 확인’과 ‘시각 확인’에서 열 이름과 UTC 시각을 비교하세요. 여기까지는 처리 이력도 없습니다.
3. **신규 2건 저장 승인**을 누르세요. 저장 후 같은 파일을 다시 미리 보면 세 행 모두 중복이라 승인 버튼이 비활성화됩니다.
4. [운영 비서](http://127.0.0.1:8000/assistant)로 돌아가 조회 키를 입력하고 **안내문 초안**을 선택하세요. 예제의 두 예정 시각이 지난 시점에는 출고 확인과 운송장 확인이 각 한 건입니다. 발송 기능은 없습니다.

UTF-8(BOM 가능) CSV, 헤더 제외 1~500행, 최대 256 KiB입니다. 아래 9개 열의 순서는 자유롭고 한글·영문 이름을 섞어도 됩니다. 추가 열과 중복 열은 거부합니다. 파일은 로컬 서버로 전송되므로 개인 주문 정보는 넣지 마세요.

| 한글 열 | API 필드 | 값 |
|---|---|---|
| 판매경로 · 주문번호 · 버전 | `source` · `order_id` · `revision` | market_a / market_b / own_store, 영숫자·밑줄·하이픈 1~80자, 1 이상 정수 |
| 주문시각 · 갱신시각 · 배송예정시각 · 배송완료시각 | `placed_at` · `updated_at` · `promised_by` · `delivered_at` | 예시 `2026-09-01T09:00:00+09:00`. 완료 전 배송완료시각은 빈칸 |
| 상태 · 금액원 | `status` · `amount_krw` | paid / shipped / delivered / cancelled / refunded, 쉼표 없는 0 이상 원 단위 정수 |

헤더 다음 주문부터 1번입니다. 첫 번째 데이터 행의 12000만 13000으로 바꾼 복사본을 빈 DB에서 미리 보면 두 번째 행은 충돌입니다. 잘못된 금액이나 시각은 오류로 표시됩니다. 원본을 수정하고 파일을 다시 선택하세요.

`POST /v1/ingestions/preview`는 적재 키와 `Content-Type: text/csv`로 파일 본문을 받습니다. 예제 명령은 기본 로컬 키를 쓰며 저장하지 않습니다.

```bash
curl http://127.0.0.1:8000/v1/ingestions/preview -H 'X-API-Key: orderlens-local-demo-key' -H 'Content-Type: text/csv' --data-binary @data/orders_sample.csv
```

#### 미리보기 후 다른 요청이 먼저 저장하면

미리보기는 DB를 잠그지 않습니다. 같은 버전이 먼저 저장되면 승인할 때 중복·충돌을 다시 판정하고 정상 행만 저장합니다. 아래는 두 창에서 [합성 예제](../data/orders_sample.csv)를 복사해 재현하는 순서입니다. 주문번호 앞의 0이 남도록 텍스트 편집기를 쓰세요.

1. 모든 `0007`을 `0017`로 바꾸고 첫 데이터 행을 끝에 복사하세요. 네 번째 데이터 행의 주문번호만 `0018`로 바꿉니다. 첫 창에서 **신규 3 · 중복 1**을 확인하고 승인 전 멈추세요.
2. 헤더와 데이터 3·4행만 남긴 별도 파일에서 3행 금액을 `15000`에서 `9200`으로 바꿉니다. 두 번째 창에서 먼저 미리 보고 두 건을 승인하세요.
3. 첫 창에서 승인하세요. 미리보기 때 제외한 2행을 빼고 **1행 저장 완료, 3행 버전 충돌, 4행 중복**이 보입니다. 표의 15,000원은 제출액입니다. 첫 파일의 금액도 9,200원으로 바꿔 다시 미리 보면 네 행 모두 중복입니다.

화면은 신규 행만 `POST /v1/ingestions?include_outcomes=true`로 보냅니다. 응답의 `outcomes`는 제출 순서대로 `accepted`, `duplicate`, `revision_conflict`, `schema_error` 중 한 값을 담습니다. 예제의 `errors[0].row_number`는 요청 기준 2입니다. 브라우저가 보관한 원본 번호 [1, 3, 4]에서 두 번째인 3행에 해당합니다. 기본 적재 응답과 `GET /v1/runs/{run_id}`에는 이 배열이 없습니다. 창을 닫으면 행별 표가 사라집니다.

### 공개 거래 파일을 DB에 적재

[공개 데이터 안내](public_retail.md)에 따라 CSV를 정제한 뒤 최신 스키마를 적용하고 적재합니다. 아래 SQLite 파일은 학습용 예시이며 기존 DB와 다른 경로를 사용합니다.

```bash
ORDERLENS_DATABASE_URL=sqlite:///retail.db python -m alembic upgrade head
python -m scripts.load_retail data/processed/retail-a --database-url sqlite:///retail.db
python -m scripts.load_retail data/processed/retail-a --database-url sqlite:///retail.db
```

첫 실행은 정제 통과 행을 저장하고, 두 번째 실행은 같은 파일 해시와 출력 해시를 확인한 뒤 새 행을 만들지 않습니다. 두 출력의 `attempt_id`는 다르며 DB 이력에는 각각 `loaded`, `already_loaded` 결과가 남습니다. 적재가 실패하면 표준 오류에 `attempt_id`, `error_code`, 제한된 설명이 JSON으로 출력됩니다. 기존 주문 API에 공개 거래가 나타나는 기능은 아직 없습니다.

### 공개 거래 집계 계획 비교

전체 자료가 든 `retail.db`에 최신 마이그레이션을 적용한 뒤 같은 국가·기간 집계를 비교합니다. 스크립트는 SQLite 전용이며 전체 스캔과 인덱스 결과가 다르면 실패합니다.

```bash
python -m scripts.benchmark_retail_sql \
  --database-url sqlite:///retail.db \
  --country Germany \
  --start 2011-01-01T00:00:00 \
  --end 2012-01-01T00:00:00 \
  --warmups 5 \
  --runs 31 \
  --output artifacts/retail_query_benchmark.json
```

원천 거래 시각에는 시간대가 없으므로 `--start`, `--end`에도 `Z`나 UTC 오프셋을 붙이지 않습니다. 출력 시간은 한 환경의 warm-cache 비교일 뿐 운영 성능 보장이 아닙니다. 컬럼 순서와 저장 공간을 함께 해석하는 방법은 [인덱스 결정 기록](decisions/retail_query_index.md)에 있습니다.

## 2. API 서버 실행

```bash
python -m alembic upgrade head
python -m uvicorn orderlens.main:app --host 127.0.0.1 --port 8000
```

Windows에서는 앞의 python을 .\.venv\Scripts\python.exe로 바꾸셔도 됩니다.

브라우저에서 [API 문서](http://127.0.0.1:8000/docs)를 열고 Authorize에 로컬 데모 키인 `orderlens-local-demo-key`를 입력합니다. Swagger 문서 화면은 CDN 연결이 필요할 수 있습니다. 아래 HTTP 요청은 문서 화면 없이도 실행됩니다.

```bash
curl -X POST http://127.0.0.1:8000/v1/ingestions \
  -H 'Content-Type: application/json' \
  -H 'X-API-Key: orderlens-local-demo-key' \
  --data-binary @data/demo_batch.json

curl 'http://127.0.0.1:8000/v1/metrics?as_of=2026-09-08T00%3A00%3A00Z' \
  -H 'X-API-Key: orderlens-local-demo-key'

curl -X POST http://127.0.0.1:8000/v1/knowledge/search \
  -H 'Content-Type: application/json' \
  -H 'X-API-Key: orderlens-local-demo-key' \
  -d '{"query":"중복 적재 버전 충돌","top_k":3}'

curl -X POST http://127.0.0.1:8000/v1/knowledge/answer \
  -H 'Content-Type: application/json' \
  -H 'X-API-Key: orderlens-local-demo-key' \
  -d '{"query":"중복 적재 버전 충돌"}'
```

첫 명령은 현재 폴더의 `orderlens.db`를 최신 스키마로 올립니다. 앱은 테이블을 자동 생성하지 않으며 적용된 리비전이 코드와 다르면 시작하지 않습니다. `scripts.demo`가 사용하는 임시 DB와 별개입니다. 로컬 키는 예제에 공개되어 있으므로 외부 공개 전에 환경 변수 ORDERLENS_API_KEY를 고유한 키로 설정해야 합니다.

### 조회 전용 키 사용

기본 데모 키에는 적재 권한이 있습니다. 두 역할을 분리하려면 앱을 시작하기 전에 아래처럼 매번 다른 두 키를 만들고 같은 터미널에서 서버를 실행합니다. 로컬 SQLite 예시입니다.

```bash
export ORDERLENS_API_KEY="$(python -c 'import secrets; print(secrets.token_hex(24))')"
export ORDERLENS_READ_ONLY_API_KEY="$(python -c 'import secrets; print(secrets.token_hex(24))')"
python -m alembic upgrade head
python -m uvicorn orderlens.main:app --host 127.0.0.1 --port 8000
```

| X-API-Key | 조회·검색·요약 | 주문 적재 |
|---|---|---|
| 없음·잘못된 값·중복 헤더 | 401 | 401 |
| ORDERLENS_READ_ONLY_API_KEY | 허용 | 403 |
| ORDERLENS_API_KEY | 허용 | 허용 |

조회 키를 비워 두면 기존 단일 키 설정이 유지됩니다. 두 키를 쓰는 경우 공개 데모 키, 같은 값, 16자 미만, 공백이나 출력 가능 ASCII 외 문자가 있으면 시작을 거부합니다. 키별로 기능을 나누며 한 매장 안의 주문 전체를 조회할 수 있습니다. 판매처 필터는 접근 제어 수단이 아닙니다. 실제 키를 저장소에 기록하지 마세요.

## 3. 구현된 API

| API | 역할 |
|---|---|
| POST /v1/ingestions/preview | 적재 키로 CSV의 신규·중복·충돌·오류를 확인. DB 쓰기 없음 |
| GET /health | DB 연결 상태 확인 |
| POST /v1/ingestions | 최대 500행을 검증하고 정상 행만 적재 |
| GET /v1/runs/{run_id} | 한 번의 적재 결과와 오류 행 위치 조회 |
| GET /v1/quality | 적재 시도 기준 오류·중복 통계 |
| GET /v1/metrics | 최신 버전 기반 전체·판매 경로별 주문 지표 |
| GET /v1/orders | 판매 경로·상태별 최신 주문 목록과 페이지 조회 |
| GET /v1/orders/attention | 배송 예정 시각이 지난 미완료 주문 조회 |
| POST /v1/knowledge/search | 업무 문서 검색, 점수 기준 미달 보류와 문서 ID·버전·근거 반환 |
| POST /v1/knowledge/answer | 1위 문서 본문과 ID·버전·인용문을 한 계약으로 반환; 기준 미달 시 보류 |
| POST /v1/assistant | 한국어 질문으로 주문 요약·지연 목록·상태별 검토 문안 조회 |
| GET /v1/brief | 운영 지표와 관련 문서를 연결한 규칙 기반 요약 |

상태 확인 경로와 API 문서는 공개되며 /v1 API는 X-API-Key를 확인합니다. 고객에게 연락하거나 주문을 변경하는 동작은 구현하지 않았습니다.

검색 응답의 `score_is_probability`는 false입니다. `abstained=true`이면 `matches`가 비어 있고, `abstention_reason`은 토큰이 겹치지 않은 `no_token_overlap` 또는 원래 1위가 기준보다 낮은 `top_score_below_minimum`입니다. `minimum_score`와 필터링 전 `top_score`를 함께 반환하지만 이 숫자를 확률로 해석하지 않습니다.

인용 답변은 수용된 1위 문서 본문을 그대로 반환합니다. `answer`와 `citations[0].quote`가 같고 인용에는 문서 ID·제목·출처·버전·검색 점수가 있습니다. 보류되면 `answer`는 null, `citations`는 빈 목록입니다. 문장을 새로 만들거나 여러 문서를 요약하는 API가 아닙니다.

### 주문 목록의 다음 페이지

```bash
curl 'http://127.0.0.1:8000/v1/orders?source=market_a&status=paid&limit=2&offset=0&as_of=2026-09-08T00%3A00%3A00Z' \
  -H 'X-API-Key: orderlens-local-demo-key'

# 예제 데이터의 첫 응답은 next_offset=2입니다. 필터와 기준 시각은 유지합니다.
curl 'http://127.0.0.1:8000/v1/orders?source=market_a&status=paid&limit=2&offset=2&as_of=2026-09-08T00%3A00%3A00Z' \
  -H 'X-API-Key: orderlens-local-demo-key'
```

`source`는 `market_a`, `market_b`, `own_store`, `status`는 `paid`, `shipped`, `delivered`, `cancelled`, `refunded` 중 하나입니다. 생략한 필터는 전체 대상을 포함합니다. 주문 시각 내림차순으로 읽고, 시각이 같으면 판매 경로와 주문 번호 오름차순입니다.

`limit`은 기본 20, 최대 100이며 `offset`은 기본 0입니다. 마지막 페이지의 `has_more`는 false, `next_offset`은 null입니다. 빈 목록도 정상 응답입니다. `as_of`를 생략하면 응답에 첫 요청의 기준 시각을 돌려주므로 다음 요청부터 그 값을 넣습니다.

페이지 사이에 과거 자료를 새로 적재하면 같은 `as_of`에서도 중복·누락이 생길 수 있습니다. 재현 조건과 선택 이유는 [페이지 조회 설계](decisions/order_pagination.md)를 확인해 주세요.

## 4. 코드 읽는 순서

| 순서 | 파일 | 이해할 질문 |
|---|---|---|
| 1 | scripts/generate_demo.py | 주문 한 건과 주문 상태 변경은 어떻게 표현할까요? |
| 2 | orderlens/schemas.py | 왜 금액·날짜·상태를 검증할까요? |
| 3 | orderlens/main.py | URL로 온 요청이 어느 함수에 전달될까요? |
| 4 | orderlens/models.py, db.py | Python 객체가 어떤 테이블에 저장될까요? |
| 5 | orderlens/ingestion.py | 중복과 충돌은 어떻게 구분할까요? |
| 6 | orderlens/analytics.py | 같은 주문의 여러 버전 중 어느 것을 집계할까요? |
| 7 | orderlens/retrieval.py, retrieval_policy.py, retrieval_evaluation.py | 검색 점수 기준을 고정 평가와 분리해 어떻게 정할까요? |
| 8 | orderlens/retrieval_weight_experiment.py | 개발 후보가 고정 평가를 통과하지 못하면 왜 설정을 유지할까요? |
| 9 | orderlens/grounded_answer.py, grounded_answer_evaluation.py | 답변과 인용을 어떻게 묶고 관련성을 따로 평가할까요? |
| 10 | orderlens/retail.py, retail_db.py | 파일 출처·Decimal·재실행은 어떻게 보존할까요? |
| 11 | orderlens/retail_analytics.py, scripts/benchmark_retail_sql.py | 조회 조건과 인덱스 계획을 어떻게 같은 결과로 비교할까요? |
| 12 | tests/ | 어떤 입력을 넣었을 때 어떤 결과를 기대할까요? |

## 5. 데이터 흐름

```mermaid
flowchart TD
    A["주문 버전 JSON"] --> B["형식과 업무 규칙 검증"]
    B -->|"정상"| C["버전 저장과 중복 확인"]
    B -->|"오류"| D["행 번호와 오류 기록"]
    C --> E["주문별 최신 버전 선택"]
    E --> F["운영 지표 API"]
```

## 6. PostgreSQL 실행 설정

Docker와 Docker Compose가 설치된 환경에서 다음과 같이 실행하도록 구성했습니다.

```bash
cp .env.example .env
docker compose up --build
```

Windows에서는 `Copy-Item .env.example .env`를 사용하실 수 있습니다. Compose는 PostgreSQL이 준비되면 일회성 `migrate` 서비스로 `alembic upgrade head`를 실행하고, 성공한 뒤 API를 내 컴퓨터의 8000번 포트에 제공합니다. 데이터 볼륨은 컨테이너를 내려도 유지됩니다.

마이그레이션 상태는 다음 명령으로 확인할 수 있습니다.

```bash
python -m alembic current
python -m alembic history
```

`python -m alembic downgrade base`는 업무 테이블과 데이터를 지우므로 학습용 임시 DB에서만 실행합니다. 자동 PostgreSQL 검사는 `_test`로 끝나는 별도 DB만 허용합니다.

### 격리 배포 리허설

Docker Compose v2와 Python 3.12가 있는 환경에서 저장소의 `projects/orderlens`로 이동합니다.

```bash
python -m scripts.check_deployment
```

실행마다 별도 프로젝트 이름과 키, DB 비밀번호, 루프백 포트를 사용합니다. 기존 .env를 쓰지 않습니다. 마이그레이션을 마친 뒤 /ready와 두 권한을 확인하고 주문을 적재합니다. DB 볼륨을 남긴 채 컨테이너를 내리고 다시 생성합니다. 지표가 같고 재전송 때 새로 저장되는 버전이 0개여야 합니다. 마지막에는 이번 검사용 프로젝트에 생성된 자원을 정리합니다. 일반 `docker compose up`으로 띄운 서비스와 별개입니다.

## 7. 다음 문서

- [설계와 지표 정의](design.md)
- [1년 학습 계획](roadmap.md)
- [첫 2주 학습 안내](first_two_weeks.md)
- [채용 공고 비교와 프로젝트 선택 근거](market_review.md)
- [자동화 범위와 다음 기능](automation_and_backlog.md)

처음에는 모든 파일을 한 번에 이해하려 하지 않으셔도 됩니다. 주문 한 건을 만들고, API로 보내고, 저장된 결과가 어떻게 집계되는지부터 따라가시면 됩니다.
