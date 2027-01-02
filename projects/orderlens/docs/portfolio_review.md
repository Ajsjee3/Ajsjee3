# OrderLens 누적 검토

## 2027-01-02 · 0.18.1 · 승인 후 원본 행 확인

시작 main [289713072bcf4e9dcbbbc213ac77fcef7cef41c7](https://github.com/Ajsjee3/Ajsjee3/commit/289713072bcf4e9dcbbbc213ac77fcef7cef41c7) · preparing · 열린 이슈·PR 없음. 지난 버전에서는 중복을 제외하면 요청 번호와 파일 번호가 달라져 거부된 주문을 찾기 어려웠습니다. 완료 기준은 중간에 다른 요청이 저장된 경우에도 원본 행별로 세 결과를 구분하고 기존 금액과 기본 API 응답을 보존하는 것입니다. [계획](../../../docs/development_plan.md) · [진행](progress.md)

| 영역 | 판정과 근거 |
|---|---|
| 문제·사용자 흐름 | 합성 시연 완료. 미리보기 → 다른 창 승인 → 첫 창 승인에서 1행 저장·3행 충돌·4행 중복 확인. 기존 요약·지연 근거·초안 검토 유지 |
| 출처·품질 | 부분 완료. [예제](../data/orders_sample.csv) 변형 4행과 합성 주문 309행 재현. 공개 GBP 거래 541,907행은 [기존 결과](../artifacts/retail_db_check.json) 확인. 실제 판매처 파일 미검증 |
| API·DB | 이번 범위 완료. 요청 2번을 원본 3행에 연결. [회귀 검사](../tests/test_order_csv.py)에서 9,200원 보존. 기본 응답·이력 조회 유지, 500행 순서 확인. 동시에 쓰는 부하와 응답 유실은 미검증 |
| 테스트·재현 | 로컬 완료. Linux · Python 3.12.16 · SQLite 3.55.0 · requirements.lock. Ruff, 212개 통과·의존성 경고 2개, 마이그레이션 4단계 왕복·실패 복구·SQLite 복원·HTTP 120건 8페이지 검증 |
| 인증·권한·배포·복구 | 시작 main 완료. [#16](https://github.com/Ajsjee3/Ajsjee3/pull/16) [PostgreSQL 16.16 복원](https://github.com/Ajsjee3/Ajsjee3/actions/runs/53123748798/job/164504657943) 별도 DB 7개 테이블·모델·리비전·응답 6개 일치, 원본 보존·정리. [권한과 격리 배포](https://github.com/Ajsjee3/Ajsjee3/actions/runs/53123748798/job/164504657681) 마이그레이션·준비·401/403/200·조회·재시작·재적재 0·정리. 이번 변경의 원격 검증은 PR 참조. 실운영 미검증 |
| 성능·검색 | 부분 완료. BM25 32문항 Top-1 0.625, 오인용 7건은 보완 필요. 비서 48문항의 범위 밖 수용 0건·과도한 보류 3건 유지. 실제 판매자 질문과 성능 재측정은 미실시 |
| 문서·시연 | 합성 범위 완료. [두 창 실행법](quickstart.md#미리보기-후-다른-요청이-먼저-저장하면)과 로컬 Chromium·Uvicorn 대조. 390px에서 가로 넘침 없음. 고정 데모는 조회 전용 |
| 기여·설명 | [기여 기록](../CONTRIBUTING.md)과 연습 분리. 본인 이해도 미평가. 실제 판매자 의견 미수집 |

### 2027-01-02 비교

두 main의 [README·실행 설정·소스·테스트 유무와 변경 링크](#현재-파일을-다시-읽은-비교)를 다시 확인하고 최근 변경 각각 3건을 읽었습니다. 두 경력은 오래된 본인 공개 진술입니다. 재직 여부를 독립 검증하지 않았고 당시 제출본인지도 확인되지 않았습니다. 외부 코드는 실행하지 않았습니다.

- [6mini/sixat 전처리](https://github.com/6mini/sixat/blob/42510b6daa3548d6a43de4cd953d8e4882354086/airflow/preprocess.py) · [2022년 데이터 엔지니어 경력](https://yoonminlee.com/2022-retrospect). 금액·기간으로 행을 선별하지만 제외한 행의 위치나 자체 회귀 검사는 확인하기 어려웠습니다. 주문 파일에서는 선별 전 번호를 보존하고 별도로 제외 건수를 보여 줍니다.
- [JaegeonYu/yesterday-s-Trip 리뷰 등록](https://github.com/JaegeonYu/yesterday-s-Trip/blob/6240d83c5943953750eda8f0e7fba96e62c20d90/src/main/java/com/trip/back/review/ReviewController.java) · [엠로 2024년 9월 경력](https://jaegeonyu.github.io/developer-portfolio/). 단일 등록은 생성 상태로 결과를 알립니다. 확인한 테스트는 컨텍스트 기동까지였습니다. 주문 묶음은 성공 응답 하나에 세 결과가 섞일 수 있어 API 순서·화면 문구·실제 DB 값을 함께 검사했습니다.

## 2027-01-01 · 0.18.0 · 주문 CSV 검토

시작 main `e7cdbdf9dec4fb0eee71893dc90c1cdefe11091c`, preparing, 열린 이슈·PR 없음. 기존 JSON 적재는 제출 뒤에야 오류를 확인할 수 있었습니다. 이번 기준은 미리보기 중 쓰기 0건, 오류·충돌 시 화면 승인 차단, 승인 후 기존 API의 재검사와 비서 조회입니다. [계획](../../../docs/development_plan.md) · [진행](progress.md) · [검증](validation.md)

| 영역 | 판정과 근거 |
|---|---|
| 문제·사용자 흐름 | 합성 시연 완료. 파일 선택 → 열·판정 확인 → 신규 버전 승인 → 운영 비서에서 초안 검토 |
| 출처·품질 | 부분 완료. [합성 CSV](../data/orders_sample.csv) 3행과 오류 복사본, 기존 주문 309행 재현. UCI 전체 541,907행은 기존 산출물만 확인. 실제 판매처 양식 미검증 |
| API·DB | 이번 범위 완료. 미리보기 SELECT 1회, 승인 전 처리 이력 0, 승인 후 1. 먼저 저장된 충돌 값 보존. 동시 쓰기·저장 결과의 원본 행 연결은 보완 필요 |
| 테스트·재현 | 로컬 완료. Python 3.12.16 · SQLite 3.55.0, Ruff·209개 통과, 경고 2개. 네 리비전 왕복, 실패 복구, SQLite 복원, 주문 재전송·120건 8페이지와 HTTP 재현 |
| 인증·권한·배포·복구 | 시작 main 리허설 완료. [PostgreSQL 16.16](https://github.com/Ajsjee3/Ajsjee3/actions/runs/52945414434/job/163921667139) 별도 DB 7개 테이블·모델·리비전·6개 응답 비교, 원본 보존·정리. [격리 재배포](https://github.com/Ajsjee3/Ajsjee3/actions/runs/52945414434/job/163921667107) 준비·401·403·200·적재·조회·재시작·정리. 변경 후 원격 결과는 PR에서 확인. 실운영 미검증 |
| 성능·검색 | 부분 완료. BM25 32문항 Top-1 0.625·오인용 7건, 비서 48문항 잘못된 수용 0·과도한 보류 3 유지. 독립 평가·부하 미측정 |
| 문서·시연 | 합성 범위 완료. [실행법](quickstart.md#주문-csv-가져오기)과 실제 HTTP·Chromium의 승인·재시도·초안 대조. 고정 8017 데모는 조회 전용 |
| 기여·설명 | 본인 이해도 미평가. [기여 범위](../CONTRIBUTING.md) 구분, 판매자 의견 미수집 |

### 2027-01-01 비교

두 main의 README·실행 설정·소스·테스트 유무와 최근 변경 3건을 다시 읽었습니다. [이전 파일별 링크](#현재-파일을-다시-읽은-비교)와 SHA는 동일합니다. 두 경력은 오래된 본인 진술이며 당시 제출본 여부는 확인되지 않았습니다. 외부 코드는 실행하지 않았습니다.

- [sixat](https://github.com/6mini/sixat/tree/42510b6daa3548d6a43de4cd953d8e4882354086) · [2022년 데이터 엔지니어 경력](https://yoonminlee.com/2022-retrospect). [전처리](https://github.com/6mini/sixat/blob/42510b6daa3548d6a43de4cd953d8e4882354086/airflow/preprocess.py)는 CSV 열에 별칭을 붙이고 금액·기간 조건으로 선별합니다. 자체 회귀 테스트와 제외된 행의 이유는 확인하지 못했습니다. 주문에서는 형식 추론으로 앞자리 0이 사라지지 않게 열별로 변환하고 오류 위치를 보여 줍니다.
- [yesterday-s-Trip](https://github.com/JaegeonYu/yesterday-s-Trip/tree/6240d83c5943953750eda8f0e7fba96e62c20d90) · [2024년 9월 엠로 경력](https://jaegeonyu.github.io/developer-portfolio/). 검색 컨트롤러의 조건 조합 분기와 README의 화면 흐름을 참고했습니다. 확인한 테스트는 컨텍스트 기동에 한정됩니다. OrderLens에서는 파일·DB 중복, 승인 전 쓰기 여부, 승인 후 비서까지 확인합니다.

## 2026-12-31 · 0.17.1 · 질문 조건 보존

시작 main `235d5cae7c639bf8481527991371b4777a5542f3` · preparing · 열린 이슈·PR 없음. 기간이나 개인을 지정한 요청에 매장 결과가 나와 CSV 입력 확장보다 먼저 고쳤습니다. 완료 기준은 고정한 범위 밖 24문항에서 조회 0건, 지원 질문의 정답 수 유지 이상, 기존 검증 통과입니다. [계획](../../../docs/development_plan.md) · [진행](progress.md) · [질문과 결과](validation.md)

| 영역 | 판정과 근거 |
|---|---|
| 문제·사용자 흐름 | 합성 시연 완료. 요약·지연·초안 흐름 유지. 지원하지 않는 조건이면 조회 전에 멈추고 대안 안내 |
| 출처·품질 | 부분 완료. 합성 309행과 소규모 공개 거래 형식 회귀. UCI 전체 541,907행은 기존 산출물 확인, 이번 재적재 없음 |
| API·DB | 이번 범위 완료. 이전 TestClient에서 매장 120건을 잘못 반환한 21건 재현. 수정 후 [실제 HTTP](../artifacts/http_smoke.json) 48건의 분류 일치, 보류 응답에 주문·수치 없음. 동시 적재 미검증 |
| 테스트·재현 | 로컬 완료. Python 3.12.16 · SQLite 3.55.0, Ruff·189개 통과·의존성 경고 2개, 네 리비전 왕복·재전송·실패 복구·SQLite 복원 |
| 인증·권한·배포·복구 | 시작 main 리허설 완료. [PostgreSQL 16.16](https://github.com/Ajsjee3/Ajsjee3/actions/runs/52828505021/job/163531926781) 별도 DB의 7개 테이블·모델·리비전·6개 응답 일치, 원본 보존·임시 DB 삭제. [권한·재배포](https://github.com/Ajsjee3/Ajsjee3/actions/runs/52828505021/job/163531926231) 401·403·200, 마이그레이션·준비·적재·조회·재기동·정리. 이번 변경의 원격 결과는 PR에서 확인. 실운영 미검증 |
| 성능·검색 | 부분 완료. BM25 32문항 Top-1 0.625, 오인용 7건 유지. 별도 비서 평가에서 잘못된 수용 21→0, 과도한 보류 7→3, 잘못된 업무 2→0. 독립 평가·부하 측정 필요 |
| 문서·시연 | 합성 범위 완료. README와 평가·HTTP JSON 대조, 로컬 문서 링크 확인. 오래된 작업 상태 표는 과거 기록으로 구분 |
| 기여·설명 | 본인 이해도 미평가. [기여 범위](../CONTRIBUTING.md)와 직접 학습을 구분. 실제 판매자 의견 미수집 |

### 이번 변경에 적용한 비교

2026-12-31에 두 main의 README·실행 설정·구현·테스트 유무와 최근 커밋 3개를 재확인했습니다. [기존 파일별 링크와 경력 출처](#현재-파일을-다시-읽은-비교)의 SHA와 같습니다. 둘 다 오래된 본인 공개 경력이며 당시 지원 제출본 여부는 확인되지 않았습니다. 외부 코드는 실행하지 않았습니다.

- [sixat](https://github.com/6mini/sixat/tree/42510b6daa3548d6a43de4cd953d8e4882354086) · [2022년 데이터 엔지니어 경력 회고](https://yoonminlee.com/2022-retrospect). DAG와 [모델 학습](https://github.com/6mini/sixat/blob/42510b6daa3548d6a43de4cd953d8e4882354086/airflow/train_model.py)은 학습·시험 입력을 나누고 예측 예시를 출력합니다. 자체 회귀 테스트는 찾지 못했습니다. OrderLens는 예문 중복을 거부하고 질문별 실패를 남깁니다. 개발 중 확인한 문장이므로 일반화 성능은 미평가입니다.
- [yesterday-s-Trip](https://github.com/JaegeonYu/yesterday-s-Trip/tree/6240d83c5943953750eda8f0e7fba96e62c20d90) · [2024년 9월 엠로 경력 표기](https://jaegeonyu.github.io/developer-portfolio/). 검색 컨트롤러가 지역·유형 조합을 구분하고 해당 분기가 없으면 예외를 냅니다. 확인한 테스트는 컨텍스트 기동만 다뤘습니다. OrderLens는 조건을 적용할 수 없을 때 매장 조회가 호출되지 않는지, HTTP에 숫자와 초안이 남지 않는지도 검사합니다.

## 2026-12-31 · 0.17.0 · 판매자 운영 비서

시작 main `780cee1cda04b5a67517800e1a3d28b2e082dbe4`, 시작 시 열린 이슈와 PR 없음. [기존 세 조건](https://github.com/Ajsjee3/Ajsjee3/actions/runs/52826459028)을 확인한 뒤 판매자가 지연 주문을 찾아 안내문까지 검토하는 흐름을 연결했습니다. [계획](../../../docs/development_plan.md) · [시연과 검증 기록](progress.md)

| 영역 | 판정과 근거 |
|---|---|
| 문제·사용자 흐름 | 데모 범위 완료. 한국어 질문·경로 선택부터 지연 순서, 확인할 일, 미발송 초안 검토까지 연결 |
| 출처·품질 | 부분 완료. 합성 주문 309행을 기존 적재기로 처리. 실제 판매자 주문 파일, 현장 의견은 없음 |
| API·DB | 이번 범위 완료. 최신 상태와 엄격한 시각 경계, 경로별 개수와 표시 제한, SQLite 및 PostgreSQL 응답 검증 |
| 테스트·재현 | 로컬 완료. Ruff·185개 통과, 의존성 경고 2개. [Chrome·PostgreSQL·재배포 실행](https://github.com/Ajsjee3/Ajsjee3/actions/runs/52827651455), 최종 결과는 [PR #18](https://github.com/Ajsjee3/Ajsjee3/pull/18)에서 확인 |
| 권한·배포·복구 | 리허설 완료. 조회 키 사용, 인증 실패 401, 적재 시도 403. 기존 복원 회귀 통과. 실제 다중 매장 권한·운영 미검증 |
| 성능·검색 | 부분 완료. 문서 평가 32문항 유지. 비서는 예문 33개와 다른 회귀 질문 15개 및 범위 외 5개 검증. 개발 중 확인한 질문이므로 일반화 성능은 미평가 |
| 문서·시연 | 데모 범위 완료. 임시 DB·고정 시각·브라우저 실행과 API 재현. 고객 발송 기능 없음 |
| 기여·설명 | 미평가. Codex 구현·검사. 사용자 직접 학습 및 실제 판매자 의견은 확인 후 별도 기록 |

동일 날짜의 아래 두 공개 경력과 연결된 저장소 main, 코드·실행 안내·변경 이력을 다시 확인했습니다. SHA와 파일 링크는 아래 12월 31일 비교와 같습니다. sixat에서 작업 순서와 모델링 단계를 분리한 점을 참고해 비서의 질문 분류와 데이터 집계를 분리했습니다. yesterday-s-Trip의 화면과 검색 컨트롤러를 참고해 경로 선택부터 검토까지 시연하고 contextLoads보다 구체적인 결과를 Chrome으로 검사했습니다. 두 저장소에서 주문 업무의 현장 정확도를 판단할 근거는 얻지 못했습니다. 외부 코드는 실행하지 않았습니다.

## 2026-12-31 · 0.16.0 · 운영 검증

시작 main `a939fd80e57a1446a9ed7dd0159411e2cc519d69`. [복원](postgres_restore_review.md) 후 남은 조건은 조회 키로 적재를 막고 격리한 서비스의 재배포로 이를 확인하는 것이었습니다. [세 CI 검사](https://github.com/Ajsjee3/Ajsjee3/actions/runs/52826043673)가 통과했습니다.

| 영역 | 판정과 근거 |
|---|---|
| 문제·사용자 흐름 | 부분 완료. 적재 담당자와 조회 도구의 접근 범위 분리. 실사용 피드백 없음 |
| 출처·품질 | 구현 범위 완료. 합성 주문 309행을 재입력해 새 버전 0개. UCI 전체 입력은 과거 기록 |
| API·DB | 이번 범위 완료. 401·403·200, 재배포 전후 120건 중 40건 지연과 전체 지표 일치 |
| 테스트·재현 | 이번 범위 완료. 로컬 Python 3.12.16 · SQLite 3.55.0에서 152개 통과, 경고 2개. PostgreSQL·Docker는 CI 실행 |
| 인증·배포·복구 | 리허설 완료. 별도 DB 복원과 [임시 Compose 재배포·정리](https://github.com/Ajsjee3/Ajsjee3/actions/runs/52826043673/job/163523563854) 검증. 매장별 분리·실배포 미검증 |
| 성능·검색 | 부분 완료. 검색·인용 회귀와 PostgreSQL 실행계획 확인. 운영 부하 검증 없음 |
| 문서·시연 | 부분 완료. [실행 안내](quickstart.md)·자동 검사 제공. 공개 서비스 운영 경험 없음 |
| 기여·설명 | 미평가. 코드와 실행은 Codex, 사용자 직접 설명·학습은 별도 |

아래 12월 31일 비교의 두 main과 파일·변경 이력을 이 변경에서도 다시 조회했습니다. SHA는 동일합니다. sixat의 작업 순서와 볼륨 설정을 참고해 DB, 마이그레이션, API의 순서와 볼륨 보존을 검사했습니다. yesterday-s-Trip의 실행 변수와 컨텍스트 테스트를 보며 OrderLens에는 외부 계정 없이 재현하는 HTTP 권한·재배포 검사를 넣었습니다. 경력 근거와 파일 링크는 아래에 있으며 외부 프로그램을 실행하지 않았습니다. [계획](../../../docs/development_plan.md) · [기록](progress.md).

## 2026-12-31 · PostgreSQL 복원

시작 main `55583a6e1ef508fb08964facad63674a24081f09`. 열린 PR #16, 취업 상태 preparing. 설치 실패를 먼저 해결해 [복원 기준과 결과](postgres_restore_review.md)를 연결했습니다. [계획](../../../docs/development_plan.md) · [개발 기록](progress.md) · [공고 재검토](market_review.md).

| 영역 | 판정과 근거 |
|---|---|
| 문제·사용자 흐름 | 부분 완료. 합성 주문 적재부터 복원 후 조회까지 재현, 실사용자 평가는 없음 |
| 출처·품질 | 구현 범위 완료. 중복과 오류, 소수 금액·출처 회귀. 전체 UCI 재적재는 과거 기록 |
| API·DB | 부분 완료. PostgreSQL 16.16의 7개 테이블·모델·리비전과 6개 조회 비교 통과. 동시 쓰기 미검증 |
| 테스트·재현 | 이번 범위 완료. Python 3.12.16·SQLite 3.55.0, 141개 통과·경고 2개, 실제 HTTP와 [CI](https://github.com/Ajsjee3/Ajsjee3/actions/runs/52778850181) 통과 |
| 인증·배포·복구 | 부분 완료. 두 DB 복원 검증. API 권한 구분과 배포 리허설은 다음 단계 |
| 성능·검색 | 부분 완료. 고정 32문항 재실행, 오인용 7건 한계 유지. 실사용 부하 미측정 |
| 문서·시연 | 부분 완료. 실행 방법과 한계 기록, 실제 배포·판매자 피드백 없음 |
| 기여·설명 | 미평가. Codex 구현 및 검사, 본인 직접 학습 여부 미확인 |

### 12월 31일 비교 확인

아래 12월 14일 항목에 연결된 두 저장소의 main과 개별 파일, 마지막 변경, 본인 경력 페이지를 다시 읽었습니다. 같은 SHA이므로 파일 링크는 아래에 유지합니다. 외부 코드를 실행하지 않았습니다. 두 공개 이력은 오래된 본인 진술이며 지원 당시 제출 자료 여부는 확인되지 않았습니다.

- [6mini/sixat](https://github.com/6mini/sixat/tree/42510b6daa3548d6a43de4cd953d8e4882354086) · [2022년 데이터 엔지니어 경력 회고](https://yoonminlee.com/2022-retrospect). 2022-03-25 종료 기록, README·DAG의 작업 순서와 Compose 볼륨을 확인했습니다. 별도 테스트나 복원 절차는 확인하지 못했습니다. OrderLens에서는 저장 장치 지정 외에 복원 후 내용까지 비교합니다.
- [JaegeonYu/yesterday-s-Trip](https://github.com/JaegeonYu/yesterday-s-Trip/tree/6240d83c5943953750eda8f0e7fba96e62c20d90) · [2024년 9월 emro 경력 표기](https://jaegeonyu.github.io/developer-portfolio/). 2024-08-13 SSE 설명 갱신, 실행 변수·Dockerfile·조건별 검색 API와 contextLoads 테스트를 확인했습니다. 서비스의 응답 보존은 별도 검증이 필요해 OrderLens에서는 복원 전후 여섯 조회를 비교합니다.

## 이전 기록 · 2026-12-14

시작 main: `21b40b88c8f5a1a05071f08e7bb82130d7526774` (0.14.0). 열린 이슈·PR 없음, 취업 상태 preparing. 이번 변경은 0.15.0이며 주 6~10시간 복습 범위로 SQLite 백업·복원 근거를 보완합니다. 채용 공고 검토일은 2026-11-30으로 14일 경과해 재조사하지 않았습니다. 다른 특강 프로젝트의 신규 파일은 보존했습니다.

## 누적 점검

| 영역 | 판정 | 근거와 한계 |
|---|---|---|
| 문제·사용자 흐름 | 부분 완료 | 주문 적재→목록·지표→문서 인용의 HTTP 시연 존재. 공개 거래 CSV→정제→DB→조회 API를 합성 입력으로 연결. 미적재·조건 불일치와 적재 파일 목록 조회 추가. 화면·실운영은 남음 |
| 데이터 출처·품질 | 완료(구현 범위) | UCI 출처·해시·거부 행·Decimal·재적재 검증. 전체 541,907행 실행은 과거 기록이며 이번에는 작은 회귀 입력만 재실행 |
| API·DB 정합성 | 부분 완료 | 주문 버전·페이지·트랜잭션·4개 리비전 회귀 검증. 동시 최초 적재 경합 등 미완료 |
| 테스트·재현 | 완료(로컬 범위) | Python 3.12.16/SQLite 3.53.1에서 scripts.check 종료 0, Ruff·134 tests·마이그레이션 왕복·복구·실제 Uvicorn HTTP 통과. 새 SQLite 전체 덤프·6개 API 응답 보존 검사 통과. PostgreSQL 기존 회귀는 PR CI 결과로 별도 확인 |
| 인증·배포·복구 | 부분 완료 | API 키, 적재 실패 복구와 live/ready 검증. 앱 연결을 닫은 SQLite 백업·원본 변경·별도 DB 복원 확인. PostgreSQL 복원·사용자별 권한·실배포·장기 DB 무응답 미검증 |
| 성능·검색 | 부분 완료 | SQL 과거 실측과 고정 32문항 평가 재실행. 검색 오인용 7건, 독립 사용자 평가 부재. 실험 후보 미채택 유지 |
| 문서·시연 | 부분 완료 | 실행 명령·JSON·실제 HTTP 일치 확인. 시각적 사용자 시연·공개 배포 미완료. 합성 CSV를 적재한 실제 HTTP에서 GBP 2.500000과 출처 1개 확인 |
| 본인 기여·설명 | 미평가 | CONTRIBUTING에 코드 작성 주체 공개. 사용자 직접 학습 확인·기록 없음; 구현을 본인 이해나 운영 경험으로 환산하지 않음 |

## 현재 파일을 다시 읽은 비교

둘 다 오래된 사례이며 2026년 최근 취업 표본은 아닙니다. 공개 경력은 본인 진술이고 독립 재직 검증은 하지 않았습니다. 아래 저장소가 합격 당시 제출본인지 확인되지 않았습니다. 외부 코드는 실행하지 않은 코드·문서 검토이며 시장 평균이나 합격 확률을 뜻하지 않습니다.

### 6mini / sixat

- [본인 2022 회고](https://yoonminlee.com/2022-retrospect): 2023-01-01 게시, 2022년 데이터 엔지니어 첫 경력에 대한 공개 진술. 확인 2026-12-14.
- main `42510b6daa3548d6a43de4cd953d8e4882354086`, [마지막 변경](https://github.com/6mini/sixat/commit/42510b6daa3548d6a43de4cd953d8e4882354086) 2022-03-25 프로젝트 종료.
- 읽은 파일: [README](https://github.com/6mini/sixat/blob/42510b6daa3548d6a43de4cd953d8e4882354086/README.md), [DAG](https://github.com/6mini/sixat/blob/42510b6daa3548d6a43de4cd953d8e4882354086/airflow/taxi-price-pipeline.py), [Compose](https://github.com/6mini/sixat/blob/42510b6daa3548d6a43de4cd953d8e4882354086/docker-compose.yml). 전처리→튜닝→학습의 의존 흐름과 목적이 드러납니다. README 실행 절차와 자체 회귀 테스트 근거는 충분히 확인하지 못했습니다. DAG의 개인 절대 경로, 오래된 이미지 설정은 복사하지 않습니다.
- 적용: 도구 수보다 실패 단계·재실행 상태를 명시하는 기준으로 비교. OrderLens는 복구 테스트가 있지만 자동 스케줄링과 사용 흐름은 부족합니다. 이번에는 저장된 데이터를 별도 DB로 복원할 수 있는지 검증합니다. Compose의 볼륨 지정만으로 백업·복원이 보장되지는 않습니다. 읽은 파일에서는 복원 검증 근거를 확인하지 못했습니다.

### JaegeonYu / yesterday-s-Trip

- [본인 경력 페이지](https://jaegeonyu.github.io/developer-portfolio/): emro 2024.09 입사 표기, 확인 2026-12-14. 입사 이후 경력 성과는 신입 기준에 넣지 않았습니다.
- main `6240d83c5943953750eda8f0e7fba96e62c20d90`, [마지막 변경](https://github.com/JaegeonYu/yesterday-s-Trip/commit/6240d83c5943953750eda8f0e7fba96e62c20d90) 2024-08-13 SSE 설명 갱신.
- 읽은 파일: [README·실행 안내](https://github.com/JaegeonYu/yesterday-s-Trip/blob/6240d83c5943953750eda8f0e7fba96e62c20d90/README.md), [AttractionController](https://github.com/JaegeonYu/yesterday-s-Trip/blob/6240d83c5943953750eda8f0e7fba96e62c20d90/src/main/java/com/trip/back/attraction/AttractionController.java), [테스트](https://github.com/JaegeonYu/yesterday-s-Trip/blob/6240d83c5943953750eda8f0e7fba96e62c20d90/src/test/java/com/trip/back/YesterdayTripApplicationTests.java), [Dockerfile](https://github.com/JaegeonYu/yesterday-s-Trip/blob/6240d83c5943953750eda8f0e7fba96e62c20d90/Dockerfile).
- 사용자 흐름 GIF, 실행 환경 변수, 조건별 검색 API와 선택 이유가 구체적입니다. 반면 확인한 테스트는 contextLoads 하나이고 외부 서비스 자격 증명이 필요해 운영 안전성을 실행 없이 단정할 수 없습니다.
- 적용: 사용자 흐름·운영 준비의 설명을 보완합니다. OrderLens의 공유 API 키는 사용자별 권한과 다릅니다. 화면·배포는 남은 격차이며 이번에는 복원 후 같은 조회 흐름이 유지되는지 검사합니다. 읽은 파일에서 백업 복원 절차·실행 결과는 확인하지 못했습니다. 코드·문구는 복사하지 않았습니다.

## 이번 완료 기준과 남은 일

백업 후 원본 변경을 먼저 확인하고, 별도 복원 DB에서 전체 스키마·행 덤프, integrity_check·foreign_key_check, 6개 조회 응답이 백업 시점과 일치하는 것이 완료 기준입니다. 합성 주문 120건·거래 2행으로 통과했습니다. 기존 기본 검사에도 추가해 매번 재현하며 [결과 JSON](../artifacts/sqlite_restore.json)에 환경·한계를 남겼습니다. 복원은 ASGI TestClient, 기존 네트워크 회귀는 실제 Uvicorn HTTP로 구분합니다.

운영 데이터 경로는 받지 않고 TemporaryDirectory 안에서만 생성·삭제합니다. SQLite backup API를 사용하며 앱 연결과 쓰기는 닫힌 상태입니다. 전체 UCI 재적재, PostgreSQL 복원, 동시 쓰기·손상 백업·오프사이트 보관·복구 시간, 실배포와 사용자 이해도는 검증하지 않았습니다. 이 실험을 운영용 복원 도구로 사용하지 않습니다.

다음은 PostgreSQL의 별도 임시 DB 복원입니다. 학습 과제: `python -m scripts.check_sqlite_restore`를 실행하고 원본의 Germany 거래는 0건인데 복원 DB의 GBP 합계가 2.500000인 이유를 설명해 보세요. [계획](../../../docs/development_plan.md) · [개발 기록](progress.md).
