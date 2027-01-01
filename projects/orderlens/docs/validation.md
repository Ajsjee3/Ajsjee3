# 검증 기록

## 2027-01-01 · 0.18.0 · CSV 검토와 승인

[재현 절차](quickstart.md#주문-csv-가져오기) · [회귀 테스트](../tests/test_order_csv.py) · [브라우저 검사](../scripts/check_assistant_ui.py)

- SQLite에서 예제 3행 미리보기의 SQL은 SELECT 한 번이었습니다. 저장 전 주문과 처리 이력은 0, 승인 후 주문 2건·이력 1건, 재검토 후 이력 1건입니다. 미리보기 후 다른 금액이 먼저 저장된 버전은 기존 적재기가 충돌로 거부하고 선행 값을 보존했습니다.
- 로컬 Chromium에서 1040px·390px 화면과 실제 HTTP를 확인했습니다. 조회 키로 403, 충돌 1건과 오류 1건이 섞인 파일은 저장 차단, 정상 파일 승인 뒤 출고·운송장 확인 각 1건입니다. 파일·키 변경 시 이전 승인을 사용할 수 없었습니다.
- UTF-8 BOM, 열 순서, 중복 열, 정수·시간대, 500행 경계, 256 KiB 초과, 잘못된 키도 검사했습니다. 실제 플랫폼 양식·개인 주문·다중 사용자 동시 적재는 검증하지 않았습니다. [누적 점검](portfolio_review.md)

## 2026-12-31 · 0.17.1 · 기간이나 개인을 지정했을 때

[합성 질문 48개](../tests/fixtures/assistant_questions.json)를 먼저 고정했습니다. 예문과 정규화 후 같은 질문은 평가기가 거부합니다. 개발 과정에서 실패 사례를 보며 표현과 예문을 보완했으므로 독립 평가나 실제 판매자 정확도로 해석할 수 없습니다.

| 확인 항목 | [변경 전](https://github.com/Ajsjee3/Ajsjee3/blob/be26cbf91911878912ad6d4f33f1b88b2908d71c/projects/orderlens/artifacts/assistant_evaluation.json) | [변경 후](../artifacts/assistant_evaluation.json) |
|---|---|---|
| 기간·개인·복합 요청을 수용한 수 (각 8개) | 6 + 8 + 7 = 21 | 0 + 0 + 0 = 0 |
| 요약·지연·초안을 맞힌 수 (각 8개) | 6 + 4 + 5 = 15 | 7 + 7 + 7 = 21 |
| 지원 질문 보류 / 다른 업무로 연결 | 7 / 2 | 3 / 0 |

`projects/orderlens`에서 `python -m scripts.evaluate_assistant`로 실패 문장까지 확인할 수 있습니다. `python -m scripts.check`는 같은 질문을 [실제 HTTP](../artifacts/http_smoke.json)로도 보냅니다. 분류와 HTTP가 일치했고 보류 27건은 건수 네 필드가 null이고 목록은 비었습니다. 나머지 21건은 전체 120건 중 지연 40건, 첫 5건을 반환했고 초안은 해당 요청에만 있었습니다. ‘출고 확인할 순서가 궁금해’ 등 정상 질문 세 개는 여전히 보류합니다. 화면에서 해당 업무 버튼으로 다시 조회할 수 있습니다.

[누적 검토](portfolio_review.md) · [실행 환경과 다음 작업](progress.md)

## 2026-11-16 · 0.11.0 로컬 검증

Linux x86_64, Python 3.12.14, SQLite 3.53.1의 기존 `requirements.lock` 환경에서 `python -m scripts.check`를 실행했습니다. 종료 코드 0, Ruff 통과, pytest 113개 통과, 기존 의존성 경고 2종입니다. Alembic 네 리비전 왕복과 모델 일치, 공개 거래 강제 실패·복구, 주문 재전송, 실제 Uvicorn HTTP 8페이지·고유 주문 120건, 인용 답변·보류 응답도 함께 통과했습니다.

제목 가중치 `1.0`, `1.5`, `2.0`, `3.0`은 고정 평가와 ID·문장이 겹치지 않는 기존 개발 질문 26개에서만 비교했습니다. 각 후보마다 최소 점수를 다시 고르고 개발 균형 정확도·정답 수용률이 같으면 더 작은 제목 가중치를 선택했습니다. 고정 질문은 후보 선택에 쓰지 않고 개발 자료에서 고른 한 후보의 채택 여부에만 사용했습니다.

| 자료·지표 | 현재 설정 | 개발 선택 후보 |
|---|---:|---:|
| 제목·본문 가중치 | 1.0 · 1.0 | 1.5 · 1.0 |
| 최소 점수 | 3.197979 | 4.186289 |
| 개발 균형 정확도 | 0.8875 | 0.90625 |
| 고정 Top-1 | 0.625 | 0.666667 |
| 고정 Recall@3 | 0.9375 | 0.895833 |
| 고정 MRR@3 | 0.770833 | 0.777778 |
| 고정 보류 정책 균형 성공률 | 0.75 | 0.729167 |
| 답변 가능 질문 보류 | 2건 | 5건 |
| 잘못된 답변 가능 질문 수용 | 7건 | 5건 |
| 무관 질문 수용 | 1건 | 1건 |

선택 후보는 순위 지표 일부와 수용 결과 정밀도를 높였지만 답변 가능한 질문을 더 많이 보류했습니다. 사전에 정한 `고정 균형 성공률의 엄격한 향상` 조건을 충족하지 않아 런타임 제목·본문 가중치 1.0과 최소 점수 3.197979를 유지했습니다. 후보별 개발 결과, 현재 설정·선택 후보의 고정 평가와 실패 행은 [가중치 실험 JSON](../artifacts/retrieval_field_weight_experiment.json)에 기록했습니다.

제목 가중치가 실제 순위를 바꾸는 작은 합성 문서, 1.0 미만·무한대·NaN 거부, 개발 선택과 고정 평가 분리, 미채택 결정을 테스트했습니다. 이 구현은 제목 토큰 빈도를 조정한 작은 실험이지 완전한 BM25F가 아닙니다. 질문도 수작업이며 실제 사용자 로그나 독립 평가가 아닙니다. 로컬 Docker Compose와 전체 UCI 자료의 PostgreSQL 적재는 이번 변경에서도 실행하지 않았습니다.

[PR #11](https://github.com/Ajsjee3/Ajsjee3/pull/11)의 [GitHub Actions 실행](https://github.com/Ajsjee3/Ajsjee3/actions/runs/43866648143)에서도 `checks`, `postgres-integration` 두 job이 통과했습니다. Python 3.12 일반 검사는 Ruff, pytest 113개와 같은 실험 결과·실제 HTTP를 확인했습니다. PostgreSQL 16 통합 검사는 head `20261019_04`, 모델 일치, 네 리비전 왕복과 기존 주문·공개 거래 복구 흐름을 통과했습니다.

## 2026-11-09 · 0.10.0 로컬 검증

Linux x86_64, Python 3.12.14, SQLite 3.53.1의 `requirements.lock` 환경에서 `python -m scripts.check`를 실행했습니다. 종료 코드 0, Ruff 통과, pytest 107개 통과, 기존 의존성 경고 2종입니다. Alembic 네 리비전 왕복과 모델 일치, 강제 적재 실패·복구, 주문 재전송, 실제 Uvicorn HTTP 8페이지·고유 주문 120건도 함께 통과했습니다.

`POST /v1/knowledge/answer`는 최소 점수를 통과한 1위 문서의 전문을 그대로 반환하며, 인용에 문서 ID·제목·출처·버전·같은 인용문·검색 점수를 포함합니다. 실제 HTTP에서는 `중복 적재 버전 충돌`이 `duplicates` 문서와 일치했고, `배송비 할인 쿠폰 정책`은 답변과 인용 없이 `top_score_below_minimum`으로 보류됐습니다.

2026-10-26에 고정한 질문과 qrels를 수정하지 않고 다음 결과를 재현했습니다.

| 지표 | 결과 |
|---|---:|
| 전체 응답 계약 무결성 | 1.0 (32/32) |
| 반환한 답변 | 23건 |
| 답변했지만 인용 없음 | 0건 |
| 답변과 인용문 불일치 | 0건 |
| 관련 질문 중 관련 문서를 인용한 답변 | 0.625 (15/24) |
| 답변한 관련 질문 중 관련 문서 인용 | 0.681818 (15/22) |
| 무관 질문 보류 | 0.875 (7/8) |
| 관련 질문 보류 | 2건 |
| 관련 질문의 잘못된 문서 인용 | 7건 |
| 무관 질문에 답변 | 1건 |

인용 형식 오류는 없었지만 검색 순위 오류는 그대로 드러났습니다. 따라서 계약 무결성 1.0을 답변 정확도 1.0으로 해석하지 않습니다. 답변은 문서 전문이며 필요한 문장만 추출하거나 여러 문서를 종합하지 않습니다. 질문은 수작업 자료이고 실제 사용자 로그나 독립 평가가 아닙니다. 결과와 실패 행은 [인용 답변 평가 JSON](../artifacts/grounded_answer_evaluation.json)에 남겼습니다.

새 참고는 `deepset-ai/haystack`의 README, 답변 자료구조, 단위 테스트, 실행 안내와 직렬화 변경 커밋입니다. 답변과 출처 문서를 한 계약으로 묶고 직렬화 형태를 회귀 테스트하는 원칙만 적용했으며 외부 코드·모델·의존성은 가져오지 않았습니다. 로컬 Docker Compose와 전체 공개 거래의 PostgreSQL 적재는 이번 변경에서 실행하지 않았습니다.

[PR #10](https://github.com/Ajsjee3/Ajsjee3/pull/10)의 [GitHub Actions 실행](https://github.com/Ajsjee3/Ajsjee3/actions/runs/42605972144)에서도 `checks`, `postgres-integration` 두 job이 통과했습니다. Python 3.12 일반 검사에서 Ruff, pytest 107개와 같은 인용 평가·실제 HTTP 결과를 확인했습니다. PostgreSQL 16.15에서는 head `20261019_04`, 모델 일치, 네 리비전 왕복과 기존 주문·공개 거래 복구 흐름을 확인했습니다.

## 2026-11-02 · 0.9.0 로컬 검증

Linux x86_64, Python 3.12.14, SQLite 3.53.1의 `requirements.lock` 환경에서 `python -m scripts.check`를 실행했습니다. 종료 코드 0, Ruff 통과, pytest 101개 통과, 기존 의존성 경고 2종입니다. Alembic head `20261019_04` 적용, base downgrade·재upgrade와 모델 일치, 강제 적재 실패·복구, 주문 재전송, 실제 Uvicorn HTTP 8페이지·고유 주문 120건도 함께 통과했습니다.

기준 선택에는 고정 평가와 ID·문장이 겹치지 않는 개발용 관련 질문 16개·무관 질문 10개만 사용했습니다. 정답 문서 1위 수용률과 무관 질문 보류율의 평균을 최대화하고, 동률이면 정답 수용률이 높은 값과 더 낮은 기준을 차례로 골랐습니다.

| 자료·지표 | 결과 |
|---|---:|
| 개발 질문에서 선택된 최소 BM25 점수 | 3.197979 |
| 개발 질문 정답 문서 1위 수용률 | 0.875 (14/16) |
| 개발 질문 무관 질문 보류율 | 0.9 (9/10) |
| 고정 평가 정답 문서 1위 수용률 | 0.625 (15/24) |
| 고정 평가 무관 질문 보류율 | 0.875 (7/8) |
| 고정 평가 답할 수 있는 질문 보류 | 2건 |
| 고정 평가 잘못된 1위 결과 수용 | 7건 |
| 고정 평가 무관 질문 수용 | 1건 |
| 고정 평가 수용 결과 정밀도 | 0.652174 (15/23) |

기존 보류 없는 기준선의 무관 질문 결과 없음 비율은 0.25였습니다. 정책 적용 뒤 0.875로 바뀌었지만, 답할 수 있는 질문도 2개 보류됐고 검색 순위 자체의 오류는 해결하지 못했습니다. 두 질문 모음 모두 수작업 자료이며 실제 사용자 로그나 독립 평가가 아닙니다. `artifacts/retrieval_evaluation.json`에 개발 자료의 선택 결과와 고정 평가의 모든 실패 행을 남겼습니다.

[PR #9](https://github.com/Ajsjee3/Ajsjee3/pull/9)의 [GitHub Actions 실행](https://github.com/Ajsjee3/Ajsjee3/actions/runs/41433052062)에서도 `checks`, `postgres-integration` 두 job이 통과했습니다. Python 3.12 일반 검사에서 Ruff, pytest 101개와 위 검색 지표, 실제 HTTP 8페이지·고유 주문 120건을 확인했습니다. PostgreSQL 16.15에서는 head `20261019_04`, 모델 일치, 네 리비전 왕복과 기존 주문·공개 거래 복구 흐름을 확인했습니다.

## 2026-10-26 · 0.8.0 로컬 검증

Linux x86_64, Python 3.12.14, SQLite 3.53.1의 기존 `requirements.lock` 환경에서 `python -m scripts.check`를 실행했습니다. 종료 코드 0, Ruff 통과, pytest 95개 통과, 기존 의존성 경고 2종입니다. Alembic head `20261019_04` 적용, base downgrade·재upgrade와 모델 일치, 강제 적재 실패·복구, 주문 재전송, 실제 Uvicorn HTTP 8페이지·고유 주문 120건도 함께 통과했습니다.

검색 평가는 운영 문서 10개와 별도 파일의 관련 질문 24개·무관 질문 8개·qrels를 사용합니다. 문서·질문 ID 중복, 질문 종류, 관련 문서 누락과 알 수 없는 참조를 테스트했습니다.

| 지표 | 결과 |
|---|---:|
| Top-1 정확도 | 0.625 |
| Recall@3 | 0.9375 |
| MRR@3 | 0.770833 |
| 무관 질문 결과 없음 | 0.25 (2/8) |
| 관련 질문 실패 행 | 9 |
| 무관 질문 오탐 행 | 6 |

[평가 JSON](../artifacts/retrieval_evaluation.json)은 각 질문의 기대 문서·검색 순위와 실패 행을 보존합니다. 수작업 질문이며 실제 사용자 로그나 독립 평가가 아니고, 작은 corpus에 맞춘 한 번의 기준선입니다. 검색 점수는 관련 확률이 아닙니다. 이후 변경은 고정 자료를 그대로 두고 개발 자료에서 보류 기준을 정한 뒤 같은 지표로 비교해야 합니다.

[PR #8](https://github.com/Ajsjee3/Ajsjee3/pull/8)의 [GitHub Actions 실행](https://github.com/Ajsjee3/Ajsjee3/actions/runs/40310364289)에서도 `checks`, `postgres-integration` 두 job이 통과했습니다. Python 3.12.15에서 Ruff, pytest 95개와 위 검색 지표, 실제 HTTP 8페이지·고유 주문 120건을 확인했습니다. PostgreSQL 16.15에서는 head `20261019_04`, 모델 일치, 네 리비전 왕복과 기존 주문·공개 거래 복구 흐름을 확인했습니다.

## 2026-10-19 · 0.7.0 로컬 검증

Linux x86_64, Python 3.12.14, SQLite 3.53.1의 기존 requirements.lock 환경에서 `python -m scripts.check`를 실행했습니다. 종료 코드 0, Ruff 통과, pytest 90개 통과, 기존 의존성 경고 2종입니다. Alembic head `20261019_04` 적용, base까지 downgrade, 재upgrade, 모델 차이 없음과 적재 시도 인덱스·CHECK 제약 검사가 통과했습니다.

`python -m scripts.check_retail_recovery`는 정제 행 두 개 중 두 번째의 `line_amount`를 계약과 다르게 바꾼 뒤 다음을 확인합니다.

- 첫 행을 DB에 전달한 뒤 실패해도 `retail_imports=0`, `retail_lines=0`
- 실패 시도는 `failed`, `data_contract`, 종료 시각과 제한된 오류 설명으로 보존
- 파일 복구 뒤 2행 적재, 같은 파일을 다시 실행하면 새 행 0개·중복 2개
- 시도 이력은 `failed → succeeded/loaded → succeeded/already_loaded`

재현 근거는 [retail_recovery.json](../artifacts/retail_recovery.json)에 있습니다. [PR #7](https://github.com/Ajsjee3/Ajsjee3/pull/7)의 [GitHub Actions 실행](https://github.com/Ajsjee3/Ajsjee3/actions/runs/39239042095)에서도 `checks`, `postgres-integration` 두 job이 통과했습니다. Python 3.12.15와 PostgreSQL 16.15에서 head `20261019_04`, 모델 일치, 네 리비전 downgrade·재upgrade를 확인했습니다. PostgreSQL 강제 실패 뒤 import·거래 행은 모두 0건이었고 `failed/data_contract` 이력이 남았습니다. 복구 실행은 2행을 넣었고 같은 파일 재실행은 신규 0행·중복 2행이었습니다. 원격 출력은 [postgres_integration.json](../artifacts/postgres_integration.json)에 기록했습니다.

미검증 범위는 유효한 원본 SHA를 읽기 전의 실패 이력, 프로세스 강제 종료와 오래된 `running` 정리, 동시에 같은 새 파일을 적재하는 경합, 자동 재시도 횟수·간격, 전체 UCI 자료의 PostgreSQL 적재입니다.

## 2026-10-12 · 0.6.0 로컬 검증

Linux x86_64, Python 3.12.14, SQLite 3.53.1의 기존 requirements.lock 환경에서 `python -m scripts.check`를 실행했습니다. 종료 코드 0, Ruff 통과, pytest 89개 통과, 의존성 경고 2종입니다. Alembic head `20261012_03` 적용, base까지 downgrade, 재upgrade, 모델 차이 없음과 복합 인덱스 컬럼 순서도 통과했습니다. 기존 합성 주문 309행 재전송, 실제 HTTP 8페이지·고유 주문 120건, 검색 평가 결과도 유지됐습니다.

새 테스트는 공개 거래 집계의 정확한 국가, 시작 포함·종료 제외 기간, 취소 표시 제외, timezone 없는 지역 시각과 GBP Decimal을 확인합니다. SQLite 비교 스크립트는 강제 전체 스캔과 강제 인덱스의 집계 결과가 다르면 중단하고 두 실행계획을 함께 기록합니다.

실제 UCI 정제 행 541,907개로 Germany의 비취소 2011년 거래를 측정했습니다. 5회 예열 뒤 순서를 번갈아 31회씩 실행했습니다.

| 항목 | 전체 스캔 | 복합 인덱스 |
|---|---:|---:|
| 결과 | 8,529행 · 수량 112,385 · GBP 213,626.000000 | 왼쪽과 동일 |
| 중앙값 | 41.062 ms | 1.917 ms |
| p95 | 46.255 ms | 2.731 ms |

인덱스 저장 공간은 27,430,912바이트이며 SQLite 파일은 140,288,000바이트에서 167,718,912바이트로 늘었습니다. [원본 JSON](../artifacts/retail_query_benchmark.json)에 환경·쿼리·계획·최소/중앙/p95/최대·한계를 함께 기록했습니다. 이는 한 로컬 warm-cache SQLite와 한 국가·기간 조건의 결과이며, 운영 성능이나 PostgreSQL 향상으로 일반화하지 않습니다.

[PR #6](https://github.com/Ajsjee3/Ajsjee3/pull/6)의 [GitHub Actions 실행](https://github.com/Ajsjee3/Ajsjee3/actions/runs/38237841801)에서 두 job이 통과했습니다. PostgreSQL 16.15의 10만 합성 행 중 Germany 1,000행을 같은 조건으로 집계한 결과는 1,000행·수량 1,000·GBP 1,000.000000이었습니다. `ANALYZE` 뒤 기본 계획은 `ix_retail_country_cancelled_time`의 `Index Scan`, 인덱스 계열 scan을 끈 기준 계획은 `Seq Scan`이었습니다. `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)`의 계획·버퍼·한 번의 시간은 [원격 근거 JSON](../artifacts/postgres_integration.json)에 기록했습니다. CI 한 번의 실행 시간은 성능 비교 주장으로 사용하지 않습니다.

미검증 범위는 전체 541,907행의 PostgreSQL 적재·비교, cold-cache, 동시 쓰기 지연, 다른 선택도의 국가·기간, 실제 업무 부하입니다. 로컬 Docker Compose도 실행하지 않았습니다.

## 2026-10-05 · 0.5.0 로컬 검증

Linux x86_64, Python 3.12.14, SQLite 3.53.1의 기존 requirements.lock 환경에서 `python -m scripts.check`를 실행했습니다. 종료 코드 0, Ruff 통과, pytest 84개 통과, 의존성 경고 2종입니다. Alembic `20260921_01 → 20261005_02` 적용, base까지 downgrade, 재upgrade, 모델 차이 없음도 통과했습니다. 기존 주문 309행 재전송과 실제 HTTP 8페이지·고유 주문 120건 결과도 유지됐습니다.

새 테스트는 다음을 확인합니다.

- 파일 SHA-256과 CSV 레코드 번호로 공개 거래의 원본 위치를 고유하게 보존
- `0.001 GBP × -3 = -0.003 GBP`, 지역 시각과 `timezone=null` 유지
- 같은 파일 재실행은 새 행 0개, 보고서가 달라지면 충돌로 중단
- 두 번째 행 오류 시 먼저 INSERT한 배치와 import 행까지 트랜잭션 롤백
- CLI가 최신 마이그레이션을 요구하고 첫 실행·재실행 결과를 JSON으로 반환

UCI 전체 정제 결과는 임시 SQLite에 실제 적재했습니다. 541,907행과 541,907개의 고유 원본 위치가 저장됐고 같은 파일을 다시 실행한 뒤에도 행 수가 같았습니다. 부호 있는 금액 합 GBP 9,769,872.054와 취소 표시 9,288행도 정제 보고서와 일치했습니다. 근거는 [retail_db_check.json](../artifacts/retail_db_check.json)입니다.

PostgreSQL 전용 스크립트에는 두 번째 리비전, `NUMERIC(16,6)`·`NUMERIC(26,6)`, timezone 없는 거래 시각, UNIQUE 제약, 합성 2행의 첫 적재·재적재를 추가했습니다. [PR #5](https://github.com/Ajsjee3/Ajsjee3/pull/5)의 [GitHub Actions 실행](https://github.com/Ajsjee3/Ajsjee3/actions/runs/37301674282)에서 두 job이 통과했습니다. 로그에서 PostgreSQL 16.15, 리비전 `20261005_02`, 최초 2행·재실행 중복 2행, `0.001000 × -3 = -0.003000`, 시간대 `null`, downgrade·재upgrade를 확인했습니다. 원격 근거는 [postgres_integration.json](../artifacts/postgres_integration.json)에 옮겼습니다.

전체 541,907행을 PostgreSQL에 적재한 것은 아니며 처리 시간·메모리·인덱스 효과도 측정하지 않았습니다. 로컬 Docker Compose와 동시 프로세스 경합도 미검증입니다.

## 2026-09-28 · 0.4.0 로컬 검증

Linux x86_64, Python 3.12.14, SQLite 3.53.1에서 기존 requirements.lock 환경으로 `python -m scripts.check`를 실행했습니다. 종료 코드 0, Ruff 통과, pytest 80개 통과, 의존성 경고 2종입니다. SQLite 마이그레이션 왕복·합성 주문 재전송·실제 HTTP 120건 페이지 조회도 통과했습니다.

추가 검증은 실제 UCI CSV 541,909행을 두 출력 디렉터리로 정제하는 명령입니다. 541,907행 통과, 음수 단가 2행 격리, 취소 표시 9,288행이며 두 보고서와 accepted/rejected JSONL의 SHA-256이 같았습니다. [품질 보고서](../artifacts/retail_quality.json), [반복 실행 비교](../artifacts/retail_replay.json), [재현 절차·데이터 해석](public_retail.md)을 함께 확인합니다.

추가 테스트는 소수 금액·취소·원본 행 구분, 오류 사유·필수 헤더, CSV 인용 줄바꿈, CLI, 기존 파일·결과 보존, 깨진 CSV와 보고서 쓰기 실패, 호출자의 Decimal 정밀도에 영향받지 않는 처리를 확인합니다. 외부 다운로드는 기본 CI에 포함하지 않으며 테스트 입력은 합성 자료입니다.

실제 자료의 DB 적재·API 조회·회계상 매출 해석·배송 지연 계산·처리 속도 벤치마크는 이번 검증 범위가 아닙니다. 로컬 Docker Compose도 실행하지 않았습니다. 아래 0.3.0의 PostgreSQL 실행 링크는 이전 버전의 근거입니다.

## 0.4.0 원격 실행 근거

[PR #4](https://github.com/Ajsjee3/Ajsjee3/pull/4)의 코드 커밋 `331cfadc111c076b3846c4594c0f36e4b767a3a2`을 검사한 [GitHub Actions 실행](https://github.com/Ajsjee3/Ajsjee3/actions/runs/36410453056)에서 두 job이 success로 완료됐습니다. 원격 로그의 Ruff 통과·pytest 80개 통과·경고 2종과 실제 HTTP 8페이지·고유 주문 120건을 확인했습니다.

별도 PostgreSQL 16.15 서비스에서 `python -m scripts.check_postgres`도 통과했습니다. 초기 저장 300·중복 5·오류 4, 재전송 저장 0·중복 305·오류 4, 지표 동일, 고유 주문 120건, 시간대 컬럼·모델 일치, downgrade·재upgrade를 확인했습니다. 공개 거래 전체 정제는 위 로컬 실행 근거이며 이 PostgreSQL 검사는 기존 주문 기능의 회귀 검증입니다.

## 2026-09-21 · 0.3.0 기록

로컬 실행 환경: Linux x86_64, Python 3.12.14, SQLite 3.53.1. 의존성 버전은 requirements.lock에 기록했습니다.

## 실행 결과

| 검증 | 결과 |
|---|---|
| Ruff 코드 검사 | 통과 |
| pytest | 61개 통과, 실패 0개; 마이그레이션 테스트 2개 포함 |
| SQLite 마이그레이션 | `20260921_01` upgrade·downgrade·재upgrade 통과 |
| 미적용 DB에서 앱 시작 | 스키마를 자동 생성하지 않고 안내 오류로 중단 |
| PostgreSQL 16.15 | GitHub Actions 임시 서비스에서 통합 검사 통과 |
| PostgreSQL 적재·재전송 | 최초 저장 300·중복 5·오류 4; 재전송 저장 0·중복 305·오류 4 |
| PostgreSQL 지표·페이지 | 재전송 전후 지표 동일; 17건씩 8페이지, 반환·고유 주문 120건 |
| PostgreSQL 스키마 | TIMESTAMP WITH TIME ZONE, 모델 차이 없음, downgrade·재upgrade 통과 |
| 합성 데이터 처리 | 입력 309행: 저장 300개, 중복 5개, 오류 4개 |
| 동일 데이터 재전송 | 새 버전 0개, 기존 버전 중복 305개, 오류 4개 |
| 재전송 전후 운영 지표 | 동일함을 비교·확인 |
| 최신 주문 집계 | 120건 |
| 예제 배송 지연 미완료 | 40건 |
| 예제 유효 주문 금액 | 481,000원 |
| 예제 배송 지연율 | 배송 완료 40건 중 20건, 0.5 |
| Uvicorn 실제 HTTP | health·적재·지표·주문 목록·경로 필터 200, 인증 누락 401 |
| 판매 경로별 지연 주문 | market_a 조회 3건 모두 요청한 경로와 일치 |
| 전체 주문 페이지 조회 | limit=17, 8페이지, 반환 120건·고유 주문 120건; 조회 중 적재 없음 |
| 주문 목록 복합 필터 | market_a·paid 조회 2건 모두 경로·상태 일치 |
| JSON·TOML·YAML | 구문 파싱 통과 |

전체 로컬 검증 명령은 `python -m scripts.check`입니다. 이 명령으로 SQLite 마이그레이션 왕복, 문서 검색 평가와 실제 HTTP 시연 서버 기동·종료도 재실행합니다.

## 어떤 위험을 확인했나요?

중복 재전송에 따른 지표 증가, 같은 버전의 내용 충돌, 이전 버전의 늦은 도착, 미래 갱신 버전 제외, 시간대 표기 차이, 기간 경계, 취소·환불 금액 제외, 분모 0, 잘못된 금액·날짜·상태, 최대 배치 크기, 트랜잭션 실패 시 전체 롤백, API 인증, 문서 근거 반환을 확인했습니다.

이번 버전에는 초기 마이그레이션이 모델의 세 테이블·UNIQUE 제약·인덱스를 만드는지, base까지 되돌렸을 때 업무 테이블과 현재 리비전이 제거되는지, 다시 적용할 수 있는지 확인하는 테스트를 추가했습니다. 마이그레이션하지 않은 DB에서 앱이 `create_all`로 문제를 가리지 않고 시작을 거부하는지도 확인했습니다.

## 검색 평가의 해석

0.1.1의 예제 문서 6개, 관련 질문 12개, 무관 질문 3개에서는 관련 질문의 Top-1, Recall@3, MRR@3이 각각 1.0이었고 무관 질문에서 결과가 없었습니다. 0.8.0은 별도 질문·정답표와 어려운 표현을 추가해 위의 낮아진 기준선과 실제 실패 행을 기록했습니다.

**두 평가 모두 코드와 함께 만든 작은 예제의 결과이므로 독립 평가도, 실제 사용자 질의 정확도도 아닙니다.** 이 수치를 실무 정확도나 사용자 성과로 표현해서는 안 됩니다.

## 결과 파일

- artifacts/demo_report.json: 재전송 전후 비교, 지표와 오류 기록
- artifacts/retrieval_evaluation.json: 질문별 검색 결과와 순위
- artifacts/http_smoke.json: 실제 HTTP 응답 상태
- artifacts/migration_check.json: SQLite 마이그레이션 왕복 결과
- artifacts/retail_db_check.json: UCI 전체 정제 행의 DB 적재·재실행 결과
- artifacts/retail_query_benchmark.json: UCI 541,907행의 SQLite 전체 스캔·인덱스 계획과 반복 측정
- artifacts/postgres_integration.json: PostgreSQL 원격 검사 결과와 실행 링크
- artifacts/checks.log: 실행 명령과 결과 요약; 전체 원격 로그는 PR의 Checks에서 확인

## 확인하지 않은 범위

이 환경에는 Docker 실행 파일이 없어 로컬 Compose 기동을 검증하지 않았습니다. PostgreSQL은 GitHub Actions의 새 임시 DB 한 개에서 순차 실행했으므로 기존 DB를 첫 리비전에 연결하는 절차, 병렬 부하와 여러 앱 인스턴스의 배포 순서는 확인하지 않았습니다. 클라우드 배포, 사용자별 데이터 분리, 대용량 성능, 실제 업무 데이터, LLM 응답 품질도 아직 검증하지 않았습니다.

테스트 중 의존성에서 deprecation 경고 2종(httpx 기반 TestClient, anyio BlockingPortal 별칭)이 발생했습니다. 테스트 실패는 없었습니다. 현재 고정 버전에서는 동작을 확인했으며 이후 의존성 갱신 때 함께 정리할 항목입니다.

## 0.3.0 원격 실행 근거

2026-09-21에 [PR #3](https://github.com/Ajsjee3/Ajsjee3/pull/3)의 코드 커밋 `414ed01b6a38e0a71c4f6d75855753dfe2c90493`을 검사한 [GitHub Actions 실행](https://github.com/Ajsjee3/Ajsjee3/actions/runs/35590864397)이 success로 완료됐습니다.

`checks` job에서 고정 의존성을 새로 설치하고 `python -m scripts.check`를 실행해 Ruff와 테스트 61개, SQLite 마이그레이션 왕복, 기존 데모와 실제 HTTP 검사를 통과했습니다. 별도 `postgres-integration` job은 공식 `postgres:16` 이미지의 16.15 서버에서 `python -m scripts.check_postgres`를 실행했습니다. 원격 로그에서 리비전 `20260921_01`, 모델 차이 없음, 시간대 보존, 적재·재전송·지표·페이지 결과와 복구를 확인했습니다.

## 0.2.0 원격 실행 근거

2026-09-14에 [PR #2](https://github.com/Ajsjee3/Ajsjee3/pull/2)의 코드 커밋 `e75ae24200aa8bdaab16fcf9658d152e5134b408`을 검사한 [GitHub Actions 실행](https://github.com/Ajsjee3/Ajsjee3/actions/runs/34834324632)이 success로 완료됐습니다. 고정 의존성 설치와 `python -m scripts.check` 단계의 성공을 확인했습니다.

원격 로그에도 Ruff 통과, pytest 59개 통과, 실제 HTTP 8페이지·반환 120건·고유 주문 120건, 주문 목록 인증 누락 401이 기록됐습니다. 이후 검증 링크를 정리한 문서 변경의 상태는 [PR Checks](https://github.com/Ajsjee3/Ajsjee3/pull/2/checks)에서 확인할 수 있습니다.

## 이전 버전의 원격 실행 근거

2026-09-09에 코드 커밋 `7d840f6b4eb6941e7997074a0ff25983061b00dd`의 [GitHub Actions 실행](https://github.com/Ajsjee3/Ajsjee3/actions/runs/34298134180)이 success로 완료됐습니다. 저장소의 `projects/orderlens`에서 고정 의존성을 설치하고 `python -m scripts.check`를 실행한 결과입니다.

위 링크는 0.1.1의 기록이며 이후 버전의 성공 근거와 구분합니다.
