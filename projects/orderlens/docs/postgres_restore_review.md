# PostgreSQL 복원 검증 · 2026-12-31

시작 main `55583a6e1ef508fb08964facad63674a24081f09` · [PR #16](https://github.com/Ajsjee3/Ajsjee3/pull/16). 12월 28일 구현에서 막힌 두 가지는 실제 복원 실행과 외부 비교였습니다. [기존 실패](https://github.com/Ajsjee3/Ajsjee3/actions/runs/52275249741)는 실행기에서 클라이언트를 설치하는 단계였습니다. [다시 실행한 검사](https://github.com/Ajsjee3/Ajsjee3/actions/runs/52778850181/job/163362255454)에서 PostgreSQL 16.16 복원에 성공했습니다.

## 무엇으로 확인했나요?

1. 전용 테스트 DB에 합성 주문을 두 번 입력하고 공개 거래 형식의 작은 입력을 실패·재시도합니다. 주문 120건의 버전 300개, 거래 2행이 포함됩니다.
2. [GitHub Actions의 서비스 ID](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts#job-context)로 같은 PostgreSQL의 pg_dump를 실행합니다. 바이너리 덤프는 실행기의 임시 디렉터리에 있고 서비스 컨테이너와 공유하는 경로가 필요 없습니다.
3. template0에서 만든 새 빈 DB에 [pg_restore](https://www.postgresql.org/docs/16/app-pgrestore.html)의 `--single-transaction`으로 복원합니다. 중간 실패 시 일부만 적용되지 않도록 합니다.
4. 7개 테이블의 전체 행과 기본키 순서, 모델 비교와 Alembic 리비전 `20261019_04`, 준비 상태·지표·품질·거래 출처·거래 합계·주문 목록 등 여섯 조회 결과가 일치했습니다. 원본 행 보존과 생성한 임시 DB 제거도 확인했습니다.

## 재현과 한계

[워크플로](../../../.github/workflows/orderlens-ci.yml)에서 postgres-integration을 실행합니다. 로컬에서는 **폐기 가능한 빈 PostgreSQL 테스트 DB**만 사용합니다. `ORDERLENS_POSTGRES_TEST_URL`에 postgresql+psycopg URL(영문·숫자·밑줄 DB 이름, 끝은 `_test`), `ORDERLENS_PG_BIN`에 클라이언트 디렉터리를 설정하고 `python -m scripts.check_postgres`를 실행합니다. DB 생성 권한이 필요합니다. 전체 통합 검사는 이 전용 DB에 데이터를 넣고 마이그레이션을 되돌립니다. 복원 단계만 원본 읽기 전용입니다.

합성 데이터와 쓰기를 중지한 동일 서버의 실험입니다. API 비교는 TestClient로 수행했습니다. DB 소유자·역할·권한, 동시 쓰기, 손상된 백업, 원격 보관, 시점 복구와 복구 시간은 미검증입니다. [누적 비교](portfolio_review.md) · [진행 기록](progress.md).
