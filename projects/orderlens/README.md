# OrderLens · 쇼핑몰 사장님을 위한 AI 운영 비서

**“오늘 어떤 주문부터 확인해야 해?”** 주문 상태와 배송 예정 시각을 비교해 오래 기다린 순서로 보여 드립니다. 결제 상태라면 출고를, 배송 중이라면 운송장 이력을 확인하도록 안내합니다. 고객에게 보낼 문구를 검토하고 복사할 수 있습니다.

## 브라우저 데모

Python 3.12 환경에서 저장소를 받은 뒤 다음 명령을 실행하세요. 이미 가상 환경과 의존성을 준비했다면 마지막 명령만 실행하면 됩니다.

```bash
cd projects/orderlens
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.lock
python -m scripts.assistant_demo
```

[내 컴퓨터에서 운영 비서 열기](http://127.0.0.1:8017/assistant) · [Windows와 일반 API 사용법](docs/quickstart.md#운영-비서-시작하기)

| 해 볼 일 | 합성 주문에서 확인할 결과 |
|---|---|
| 주문 요약 선택 | 전체 120건 중 지연 40건. 출고 확인 20건, 운송장 확인 20건 |
| 판매 경로를 마켓 A로 변경 | 전체 42건 중 지연 14건. 같은 주문 번호가 다른 마켓에 있어도 따로 계산 |
| 안내문 초안 선택 | 주문별 예정 시각·경과 시간과 확인할 일, 수정 가능한 미발송 문구 |
| “최근 한 달 배송 지연” 입력 | 기간을 적용할 수 없어 이전 건수와 초안을 지우고 지원 범위를 안내 |
| “고객에게 문자 발송해 줘” 입력 | 지원 범위를 안내하고 이전 주문과 초안을 화면에서 지움 |

기준은 2026년 9월 8일 오전 9시(한국 시간)입니다. 데모는 합성 주문으로 임시 SQLite DB를 만들고 종료할 때 정리합니다. 기존 주문 DB나 외부 AI 서비스에 연결하지 않습니다.

“오늘”은 기준 시각까지의 누적 현황을 뜻합니다. [질문 분류기](orderlens/intents.py)는 지원하는 표현과 가장 가까운 예문의 업무가 일치할 때만 조회합니다. [기간·개인·복합 질문 24개](docs/validation.md)에서 매장 전체 결과를 잘못 보여 준 경우는 21건에서 0건으로 줄었습니다. 지원 질문 24개 중 3개는 여전히 보류합니다.

[주문 조회와 문구](orderlens/assistant.py)는 SQL과 두 가지 상태별 문안을 사용합니다. 생성형 LLM은 사용하지 않습니다. 매출 예측, 실제 지연 원인 추정, 배송일 확약, 고객 발송과 주문 변경은 지원하지 않습니다.

`Python 3.12` · `FastAPI` · `SQLAlchemy` · `PostgreSQL` · `SQLite` · `Alembic` · `pytest`

## 주문 CSV를 검토하고 저장하기

같은 파일을 다시 넣거나 같은 주문 버전에 다른 금액을 넣었을 때, 저장 전에 차이를 확인할 수 있습니다. [일반 서버에서 CSV 가져오기](docs/quickstart.md#주문-csv-가져오기)는 조회 전용 데모와 분리했습니다.

빈 DB에서 [합성 CSV 3행](data/orders_sample.csv)을 열면 **신규 2건, 중복 1건**입니다. 시각은 UTC로 맞추고 판매 경로가 다르면 별도 주문으로 봅니다. 오류나 충돌이 있으면 승인을 막습니다.

검토 중에 다른 요청이 같은 버전을 먼저 저장할 수 있어 승인할 때 다시 검사합니다. [합성 4행 실험](docs/quickstart.md#미리보기-후-다른-요청이-먼저-저장하면)에서는 중복인 2행을 빼고 제출해도 **1행 저장, 3행 버전 충돌, 4행 중복**으로 표시됐습니다. 3행은 먼저 저장된 금액을 유지했습니다.

## 어떤 문제를 다루나요?

같은 주문이라도 결제, 배송, 취소를 거치면 여러 행으로 들어옵니다. 이 행들을 그대로 합산하면 주문 수와 금액이 부풀려집니다. 이미 받은 데이터를 다시 처리했을 때도 같은 문제가 생깁니다.

OrderLens는 판매 경로와 주문 번호를 묶어 주문을 구분하고, 버전별 변경 내역을 저장합니다. 집계와 목록 조회에는 조회 시점에 해당하는 최신 버전만 사용합니다. 판매 경로·상태별 주문 목록, 지연 주문 조회와 운영 문서 검색을 제공합니다.

## 주요 구현

| 문제 | 처리 방식 | 확인할 코드 |
|---|---|---|
| 같은 데이터가 다시 들어옴 | 버전 식별자와 정규화된 내용의 해시로 중복·충돌 구분 | [ingestion.py](orderlens/ingestion.py) |
| 이전 상태가 늦게 도착함 | SQL 윈도 함수로 주문별 최신 버전 선택 | [analytics.py](orderlens/analytics.py) |
| 일부 행의 금액·날짜가 잘못됨 | 정상 행을 적재하고 오류 행의 위치와 사유를 기록 | [schemas.py](orderlens/schemas.py) |
| 특정 판매 경로의 지연 주문이 필요함 | 최신 상태와 경로를 고른 후 정렬·조회 한도 적용 | [필터 설계](docs/decisions/source_filter.md) |
| 주문 목록을 나눠 읽어야 함 | 최신 상태를 필터링하고 고정 정렬 후 SQL LIMIT·OFFSET 적용 | [페이지 조회 설계](docs/decisions/order_pagination.md) |
| DB 구조 변경 이력이 필요함 | Alembic 리비전을 적용하고 앱 시작 전에 스키마 버전 확인 | [마이그레이션 설계](docs/decisions/schema_migrations.md) |
| 공개 거래의 단위와 품질을 확인해야 함 | GBP Decimal·취소 표시를 보존하고 오류 행·출처·해시를 기록 | [공개 데이터 정제](docs/public_retail.md) |
| 같은 공개 파일이 다시 들어옴 | 파일 해시와 CSV 레코드 번호를 고유 키로 두고 한 트랜잭션에 분할 적재 | [DB 적재 설계](docs/decisions/retail_db_ingestion.md) |
| 실제 규모의 국가·기간 집계가 전체 행을 읽음 | 같은 조건의 실행계획을 비교하고 동등 조건 뒤에 시각 범위를 둔 복합 인덱스 적용 | [인덱스 비교](docs/decisions/retail_query_index.md) |
| 적재 실패가 롤백 뒤 사라짐 | 실행 시도는 먼저 남기고 데이터 트랜잭션을 분리해 실패·복구·재실행 결과 기록 | [복구 기록 설계](docs/decisions/retail_load_recovery.md) |
| 운영 기준을 찾아야 함 | BM25로 문서 ID·버전을 반환하고 별도 질문·정답표로 실패 사례까지 평가 | [retrieval_evaluation.py](orderlens/retrieval_evaluation.py) |
| 단어가 조금 겹친 무관 질문도 근거가 반환됨 | 별도 개발 질문으로 최소 점수를 선택하고 기준 미만 검색 결과를 명시적으로 보류 | [retrieval_policy.py](orderlens/retrieval_policy.py) |
| 답변과 출처 문서가 분리될 수 있음 | 검색 1위 문서 전문과 ID·버전·인용문을 한 계약으로 묶고 보류 시 모두 비움 | [grounded_answer.py](orderlens/grounded_answer.py) |
| 제목을 더 반영하면 검색이 좋아지는지 불명확함 | 개발 질문에서 가중치·점수를 고르고 고정 평가가 나빠지면 설정을 유지 | [가중치 실험](docs/decisions/retrieval_field_weight_experiment.md) |

## 실행

저장소를 받은 뒤 `projects/orderlens`에서 실행합니다. 외부 서비스 계정이나 유료 API 키는 필요하지 않습니다.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.lock
python -m scripts.check
```

Windows 실행법, 서버 기동, 요청 예시는 [실행 안내](docs/quickstart.md)에 있습니다.

서버를 켜고 예제 데이터를 적재한 뒤 다음 요청으로 결제 상태의 주문을 2건씩 조회할 수 있습니다.

```bash
curl 'http://127.0.0.1:8000/v1/orders?source=market_a&status=paid&limit=2&offset=0&as_of=2026-09-08T00%3A00%3A00Z' \
  -H 'X-API-Key: orderlens-local-demo-key'
```

다음 요청에는 응답의 `next_offset`을 넣고 `as_of`와 필터를 유지합니다. 마지막 페이지는 `has_more: false`, `next_offset: null`입니다.

### 조회 권한과 배포 확인

조회만 필요한 도구에는 `ORDERLENS_READ_ONLY_API_KEY`를 설정합니다. 조회 키로 적재를 시도하면 403을 반환하며 처리 이력을 만들지 않습니다. 기존 `ORDERLENS_API_KEY`는 조회와 적재가 모두 가능합니다. 단일 키 데모와 [두 키 설정](docs/quickstart.md#조회-전용-키-사용)을 구분하세요.

`python -m scripts.check_deployment`는 별도 Docker Compose 프로젝트를 생성해 마이그레이션과 권한을 확인합니다. 합성 주문 적재 후 DB 볼륨만 유지해 컨테이너를 다시 만들고, 지표와 재전송 결과를 확인한 뒤 정리합니다. [리허설 실행법](docs/quickstart.md#격리-배포-리허설)

## 재현 결과

기준 시각을 `2026-09-08T00:00:00Z`로 고정한 합성 주문 데이터입니다.

| 확인 항목 | 결과 |
|---|---|
| 최초 309행 입력 | 저장 300개 · 중복 5개 · 오류 4개 |
| 같은 309행 재전송 | 새 버전 0개 · 중복 305개 · 오류 4개 |
| 최신 주문 집계 | 120건 |
| 배송 예정 시각이 지난 미완료 주문 | 40건 |
| 재전송 전후 지표 | 동일 |
| 고정된 주문 목록을 17건씩 실제 HTTP 조회 | 8페이지 · 120건 · 중복·누락 0건 |
| 임시 SQLite 초기 마이그레이션 | upgrade · downgrade · 재upgrade 성공 |
| PostgreSQL 16.15 통합 검사 | 주문 재전송·120건 페이지 유지 · 공개 거래 실패·복구·재실행 · 10만 행 Index Scan · 네 리비전 왕복 |
| UCI 공개 거래의 임시 SQLite 적재 | 541,907행 · 고유 원본 위치 541,907개 · GBP 합계 9,769,872.054 |
| 같은 공개 파일 재적재 | 새 행 0개 · 중복 541,907개 · DB 행 수 유지 |
| Germany 비취소 2011년 집계 | 8,529행 · 수량 112,385 · 부호 있는 금액 GBP 213,626.000000 |
| 같은 DB의 강제 계획 비교 | 전체 스캔 중앙값 41.062 ms · 복합 인덱스 1.917 ms · 각 31회 |
| 강제 적재 실패 뒤 복구 | 실패 뒤 거래 0행 · 실패 이력 1건 · 복구 2행 · 재실행 새 행 0개 |
| BM25 고정 평가집합 | 문서 10개 · 관련 질문 24개 · 무관 질문 8개 |
| BM25 기준선 | Top-1 0.625 · Recall@3 0.9375 · MRR@3 0.770833 |
| 무관 질문 보류 | 결과 없음 2/8 · 오탐 6건 |
| 보류 기준 개발 자료 | 관련 질문 16개 · 무관 질문 10개 · 최소 BM25 점수 3.197979 |
| 고정 평가에 보류 기준 적용 | 정답 문서 1위 수용 15/24 · 무관 질문 보류 7/8 · 답할 수 있는 질문 보류 2건 |
| 인용 답변 계약 평가 | 답변 23건 · 인용 누락 0건 · 답변/인용문 불일치 0건 |
| 관련 문서를 인용한 답변 | 관련 질문 전체 15/24 · 답변한 관련 질문 15/22 · 잘못된 문서 인용 7건 |
| 개발 질문의 제목 가중치 선택 | 제목 1.5 · 본문 1.0 · 최소 점수 4.186289 · 균형 정확도 0.90625 |
| 고정 평가의 가중치 후보 비교 | Top-1 0.625 → 0.666667 · 균형 성공률 0.75 → 0.729167 · 미채택 |

명령 한 번으로 임시 DB 마이그레이션, 강제 적재 실패·복구, 적재·재전송, 지표 비교, 검색·인용 답변 평가, 실제 HTTP 요청까지 재실행합니다. 원본 결과는 [검색 평가](artifacts/retrieval_evaluation.json), [제목 가중치 실험](artifacts/retrieval_field_weight_experiment.json), [인용 답변 평가](artifacts/grounded_answer_evaluation.json), [SQLite 마이그레이션](artifacts/migration_check.json), [실패·복구](artifacts/retail_recovery.json), [공개 거래 DB 적재](artifacts/retail_db_check.json), [SQL 계획 비교](artifacts/retail_query_benchmark.json), [PostgreSQL 통합 검사](artifacts/postgres_integration.json), [demo_report.json](artifacts/demo_report.json), [HTTP 결과](artifacts/http_smoke.json), [검증 기록](docs/validation.md)에 남깁니다.

## 설계에서 정한 기준

- `source + order_id + revision`이 같으면서 내용이 다르면 기존 데이터를 덮어쓰지 않고 충돌로 기록합니다.
- `as_of`보다 늦게 갱신된 버전을 제외한 뒤 최신 상태를 선택합니다.
- 목록은 주문 시각 내림차순, 판매 경로·주문 번호 오름차순입니다. `as_of`를 고정해도 과거 자료가 새로 적재되면 페이지 경계가 달라질 수 있습니다.
- 앱은 DB 테이블을 자동 생성하지 않습니다. 서버 시작 전에 Alembic head를 적용하고, 코드와 DB의 리비전이 다르면 시작을 중단합니다.
- 공개 거래 단가는 `NUMERIC(16,6)`, 행 금액은 `NUMERIC(26,6)`으로 저장합니다. 원천에 없는 시간대와 원화 금액을 만들지 않습니다.
- 공개 거래 기간은 시작을 포함하고 종료를 제외합니다. `(country, is_cancellation, invoice_at_local)` 인덱스의 조회 이득과 저장 공간 비용을 함께 기록합니다.
- 공개 거래 적재 시도와 데이터 INSERT는 트랜잭션을 분리합니다. 실패 데이터는 롤백하되, 원본·보고서 해시와 제한된 오류는 시도 이력에 남깁니다.
- 취소·환불 주문은 유효 주문 금액에서 제외합니다. 배송 완료 주문이 없으면 지연율은 `null`입니다.
- 검색 점수는 확률이 아닙니다. 현재 검색은 BM25이며 요약은 규칙 기반입니다. 평가 질문은 실제 사용자 로그가 아니라 수작업한 고정 예제입니다.
- 최소 점수는 고정 평가와 분리한 개발 질문에서만 선택합니다. API는 `abstained`, `abstention_reason`, `minimum_score`, `top_score`를 함께 반환해 보류와 무검색을 구분합니다.
- 인용 답변은 수용된 1위 문서 전문을 그대로 반환하고 `answer`와 `citations[0].quote`를 같게 유지합니다. 인용 형식이 완전해도 문서 관련성이 보장되지는 않습니다.
- 제목 가중치 후보는 개발 질문으로만 선택하고 고정 평가에서 전체 성공률이 현재 설정보다 높을 때만 채택합니다. 이번 후보는 순위 정확도만 오르고 보류까지 포함한 성공률은 낮아져 적용하지 않았습니다.

상세 내용은 [설계 문서](docs/design.md)에서 확인할 수 있습니다.

## 상태 점검과 다음 작업

**0.15.0:** `python -m scripts.check_sqlite_restore`는 임시 SQLite에 합성 주문 120건과 거래 2행을 적재하고 백업합니다. 원본의 Germany 거래를 삭제한 뒤 별도 DB에 복원해 전체 스키마·행과 주문·지표·품질·출처·거래·readiness 응답이 백업 시점과 같은지 검사합니다. [결과](artifacts/sqlite_restore.json)에 환경과 한계를 남겼습니다. 기본 검사에도 포함됩니다.

앱 연결과 쓰기를 닫은 상태의 실험이며 기존 DB 경로를 받지 않습니다. 복원 API 검사는 ASGI TestClient이고 기존 실제 Uvicorn HTTP 검사와 구분합니다. 동시 쓰기, 손상된 백업, 외부 보관과 복구 시간은 미검증입니다.

PostgreSQL 16.16에서도 별도 빈 DB로 복원해 7개 테이블의 행, 모델과 리비전, 6개 API 결과, 원본 보존과 임시 DB 제거를 검증했습니다. [재현 방법과 한계](docs/postgres_restore_review.md)에서 실행 결과를 확인할 수 있습니다.

**0.14.0:** 집계 응답의 `loaded_source_count`는 DB 전체의 적재 완료 파일 수입니다. `data_status`는 `not_loaded`(완료 파일 없음), `no_matching_rows`(적재는 있지만 조회 조건에 해당하는 비취소 행 없음), `available`(조회 행 있음)입니다. 파일 수와 집계를 한 SQL 문장에서 읽어 별도 조회 사이의 상태 차이를 피합니다. 원천 데이터 전체 수집 완료나 적재 작업 실행 중 여부를 뜻하지는 않습니다.

`GET /v1/retail/sources?limit=20&offset=0`은 인증 후 적재 파일의 SHA-256·데이터셋 이름·출처 범위·라이선스·통화·허용/거부 행 수·적재 시각을 반환합니다. `next_offset`으로 다음 페이지를 요청합니다. 기본 20개, 최대 100개이며 해시 오름차순입니다. 전체 적재 목록이지 특정 국가·기간 집계에 기여한 파일만의 목록은 아닙니다. 원본 URL·로컬 경로·실패 오류는 반환하지 않습니다. 페이지 사이에 새 파일이 추가되면 중복·누락 가능성이 있어 고정 스냅샷으로 해석하지 않습니다.

**0.13.0:** 정제·적재한 공개 거래를 `GET /v1/retail/summary`로 조회합니다. 원화 주문과 분리하며 국가 일치, 원천 지역 시각의 `[시작, 종료)` 구간, 취소 표시 제외 조건을 사용합니다. GBP 합계는 소수 손실을 피하도록 JSON 문자열입니다. 취소 원거래 연결을 하지 않으므로 회계상 순매출로 해석하지 않습니다.

기존 [공개 거래 적재 절차](docs/public_retail.md)로 서버와 같은 DB에 데이터를 넣은 후 실행합니다. 값이 없으면 건수·수량·금액 0을 반환하며 상태 필드로 미적재와 조건 불일치를 구분합니다.

```bash
curl -G 'http://127.0.0.1:8000/v1/retail/summary' \
  -H "X-API-Key: $ORDERLENS_API_KEY" \
  --data-urlencode 'country=Germany' \
  --data-urlencode 'start_at_local=2011-01-01T00:00:00' \
  --data-urlencode 'end_at_local_exclusive=2012-01-01T00:00:00'
```

원천에 시간대 정보가 없으므로 `Z`나 `+09:00`은 422로 거부합니다. 인증 누락은 401입니다. 0.15.0 당시 로컬 검증은 134개 테스트와 실제 HTTP에서 합성 CSV 정제→적재→조회 GBP `2.500000` 및 출처 1개를 확인했습니다. 전체 UCI 자료는 이번 실행에서 다시 적재하지 않았습니다.

**0.12.0:** `/live`는 DB 조회 없이 200을 반환합니다. `/ready`는 DB 연결과 Alembic 리비전 표식을 읽어 준비됐으면 200, 연결 오류나 리비전 불일치면 503을 반환합니다. 두 경로는 인증 없이 조회할 수 있고 오류에 접속 정보는 포함하지 않습니다. 기존 `/health`는 DB 연결 검사로 유지합니다.

서버 실행 후 `curl -i http://127.0.0.1:8000/ready`로 확인합니다. `python -m pytest tests/test_health.py -q`는 연결 오류·리비전 누락/불일치·복구를 재현합니다. 시작 시 스키마가 잘못되면 기존처럼 서버 시작 자체를 거부합니다. readiness는 전체 테이블 무결성, 검색 정확도나 응답 시간 보장을 뜻하지 않습니다. 실제 배포의 probe 설정·DB 장기 무응답은 미검증입니다.

[누적 완성도와 비교 기록](docs/portfolio_review.md)에 근거와 남은 과제를 정리했습니다.

### 이전 검색 실험 (0.11.0)

제목 가중치 `1.0`, `1.5`, `2.0`, `3.0`과 각 최소 점수를 고정 평가와 분리된 개발 질문으로 비교했습니다. 개발 자료에서는 제목 `1.5`가 선택됐지만 고정 32문항에서 Top-1은 `0.625 → 0.666667`, Recall@3은 `0.9375 → 0.895833`, 보류까지 포함한 균형 성공률은 `0.75 → 0.729167`이었습니다.

잘못된 답변 가능 질문 수용은 7건에서 5건으로 줄었지만 답변 가능 질문 보류가 2건에서 5건으로 늘었습니다. 사전에 정한 채택 기준을 통과하지 못해 API는 제목·본문 `1.0`, 최소 점수 `3.197979`를 유지합니다.

[PR #11](https://github.com/Ajsjee3/Ajsjee3/pull/11)의 [GitHub Actions](https://github.com/Ajsjee3/Ajsjee3/actions/runs/43866648143)에서 Python 3.12 일반 검사와 PostgreSQL 16 통합 검사가 통과했습니다.

[작업 목록](docs/automation_and_backlog.md) · [개발 기록](docs/progress.md) · [참고 저장소](docs/references.md) · [기여 안내](CONTRIBUTING.md)
