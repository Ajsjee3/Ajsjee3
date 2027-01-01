# 이호준

영남대학교 컴퓨터공학과에서 공부하고 있습니다. 금융 IT와 데이터 기반 서비스에 관심이 있으며, 데이터의 적재·조회 정확성, API의 안정성, 클라우드 환경의 접근 제어를 중심으로 프로젝트를 진행하고 있습니다.

## 대표 프로젝트

### [OrderLens | 쇼핑몰 사장님을 위한 AI 운영 비서](https://github.com/Ajsjee3/Ajsjee3/tree/main/projects/orderlens)

한국어로 질문하면 주문 현황과 배송이 지연된 주문을 확인할 수 있습니다. 판매자는 주문별로 출고 여부나 운송장 이력을 확인한 뒤 고객 안내 초안을 검토합니다.

- **기술:** Python, FastAPI, SQLAlchemy, PostgreSQL, SQLite, Alembic, pytest
- **[주문 CSV 가져오기](projects/orderlens/docs/quickstart.md#주문-csv-가져오기)** · 저장 전에 중복과 오류를 확인합니다. 합성 예제 3행을 검토하고 승인하면 새 버전 2개만 저장됩니다.
- **운영 비서** · 로컬 TF-IDF 질문 분류, 최신 주문 SQL 집계, 배송 지연 우선순위와 상태별 안내 초안. 고객에게 자동 발송하지 않습니다.
- **[브라우저 데모](https://github.com/Ajsjee3/Ajsjee3/tree/main/projects/orderlens#브라우저-데모)** · 합성 주문 120건 중 지연 40건을 출고 확인 20건과 운송장 확인 20건으로 분류합니다.
- **검증:** 합성 주문 309행 재전송 시 새 버전 0개, 집계 결과 동일. 공개 거래 데이터 541,907행 재적재 시 새 행 0개.
- **복구:** SQLite와 [PostgreSQL 16.16](https://github.com/Ajsjee3/Ajsjee3/actions/runs/52778850181)에서 별도 DB로 복원한 뒤 데이터와 6개 조회 응답의 일치를 확인했습니다. [Docker 배포 리허설](https://github.com/Ajsjee3/Ajsjee3/actions/runs/52826043673/job/163523563854)로 조회 권한 분리와 재배포 후 주문 보존을 검증했습니다. 실운영 배포는 미검증입니다.

[코드와 실행 방법](https://github.com/Ajsjee3/Ajsjee3/blob/main/projects/orderlens/README.md) · [설계](https://github.com/Ajsjee3/Ajsjee3/blob/main/projects/orderlens/docs/design.md) · [검증 결과](https://github.com/Ajsjee3/Ajsjee3/blob/main/projects/orderlens/docs/validation.md) · [개발 기록](https://github.com/Ajsjee3/Ajsjee3/blob/main/projects/orderlens/docs/progress.md)

### [FinanceRAG | 금융 문서 검색·질의응답 서비스](https://github.com/Ajsjee3/Ajsjee3/tree/main/projects/gpu-llm-agent-pbl)

삼성전자 2024년 2·3분기 공식 실적 자료를 대상으로 질문하고, 답변의 근거 문단과 원문 출처를 확인할 수 있는 금융 AI 교육 프로젝트입니다.

- **기술:** Python, FastAPI, RAG, TF-IDF, GPU 기반 LLM, 하이브리드 검색
- **주요 기능:** 금융 문서 검색, 출처 및 발표일 표시, 응답시간 측정, CPU 미리보기 모드, 강의 LoRA 어댑터 연결
- **검증:** CPU 서버에서 실제 HTTP 요청 및 3분기 매출 79.10조 원과 공식 발표 링크 확인. GPU 추론 품질과 LoRA 전후 성능은 미측정입니다.

[FinanceRAG 실행 방법과 구현 범위](https://github.com/Ajsjee3/Ajsjee3/tree/main/projects/gpu-llm-agent-pbl) · [GPU·Agent 실습 및 평가 기록](https://github.com/Ajsjee3/GPU-LLM-Agent-PBL)

### [NCP Private Banking Infrastructure | 은행 클라우드 인프라](https://github.com/Ajsjee3/ncp-private-banking-infrastructure)

핀테크·은행·신용평가사 간 소액 대출 서비스가 사설망에서 연동되도록 구성한 교육용 팀 인프라 프로젝트입니다.

- **기술:** Naver Cloud Platform, VPC Peering, Private ALB, Cloud DB for MySQL, ACG, Bastion, Secure Access, Linux
- **팀 검증:** Private 서버의 HTTP 200 응답, 핀테크 3개 서비스와의 심사 요청 연동 확인
- **개인 확인 범위:** Secure Access 연결 성공 확인. 은행 애플리케이션은 강사 제공 자료이며, 팀 환경 구축을 개인 단독 성과로 주장하지 않습니다.

[아키텍처·검증 결과·팀과 개인 기여 범위](https://github.com/Ajsjee3/ncp-private-banking-infrastructure)

## 기술 및 학습

- **Backend / Data:** Python, FastAPI, REST API, SQL, PostgreSQL, SQLite
- **Infrastructure:** Linux, Naver Cloud Platform, VPC, 네트워크 접근 제어
- **AI:** RAG, 문서 검색, LLM 기반 서비스
- **Engineering:** Git, 자동 테스트, 마이그레이션, 장애 복구, 재현 가능한 검증

[OrderLens 기여 범위](https://github.com/Ajsjee3/Ajsjee3/blob/main/projects/orderlens/CONTRIBUTING.md)와 [개인 학습 기록](https://github.com/Ajsjee3/Ajsjee3/blob/main/projects/orderlens/docs/learning_log.md)을 구분해 관리합니다.

## 이전 프로젝트

[LLM-project](https://github.com/Ajsjee3/LLM-project) · Unity 프로젝트와 LangChainServer 코드
