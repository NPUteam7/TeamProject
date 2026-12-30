# generate-tasks.md — 개발 작업 분해 및 체크리스트
> 다정이, 말벗 / C 백엔드 / 기준 2026-12-30
> PRD: create-prd.md | 실행·검증 규칙: process-task-list.md

## 1. AI에게 전달하는 작업 지침
1. PRD를 읽고 기능 요구사항 ID에 대응하는 상위 작업 및 작은 하위 작업을 작성한다.
2. 기존 API·데이터 모델을 우선 확인하고, 수정할 파일과 테스트 기준을 적는다.
3. 구현 완료와 검증 완료를 구분한다. 사용자 확인이나 테스트 증거가 없는 항목은 체크하지 않는다.
4. 한 하위 작업씩 실행하고 범위 확대는 승인받는다. 이 목록을 작업 진행에 따라 갱신한다.

## 2. 작업 목록 (현재까지의 개발 이력을 기준으로 재구성)
- [x] Step 1 — 프로젝트 기본 설정 (FR-01)
  - [x] FastAPI 프로젝트 및 app 패키지 구성
  - [x] 가상환경, 의존성, 서버 실행 및 Swagger 접근
  - [x] GET / 및 GET /health 구현
- [x] Step 2 — NPU 모델 연결 (FR-01)
  - [x] 환경변수 설정 및 NPU 서비스 모듈 분리
  - [x] 모델 목록 확인 및 실제 답변 생성 테스트
  - [x] 404/502 오류 디버깅, 답변 길이 조정
- [x] Step 3 — OCR JSON 입력 처리 (FR-02)
  - [x] 문서 및 항목 Pydantic 스키마 정의
  - [x] POST /document 입력 검증, 정상/불명확 항목 구분
  - [x] 필수 items 누락 422 오류 재현 및 정상 요청 확인
- [x] Step 4 — 문서 요약 (FR-05)
  - [x] 정상 인식 항목만 LLM에 전달
  - [x] 불명확 항목 경고 및 요약 근거 ID 관리
  - [x] 근거 부족 시 재촬영 안내 및 기본 요약 테스트
- [x] Step 5 — 임시 RAG 및 검색 인터페이스 (FR-11의 초기 개발)
  - [x] mock_knowledge 기반 검색 기능 및 /rag/search 테스트
  - [x] 촬영 문서와 공식 문서 구분 및 검색 연동 구조 마련
  - [ ] B의 실제 공식 Qdrant 검색 모듈 교체·통합 (Step 11)
- [x] Step 6 — 세션 관리 (FR-03)
  - [x] 새 세션 생성 및 ID 조회
  - [x] 세션별 문서 저장·상태 관리
- [x] Step 7 — 면허 조건 필터링 (FR-04)
  - [x] 면허 종류 선택 API 및 적용 항목 선별
  - [x] 요약·질의응답에 선택 조건 반영
- [x] Step 8 — 세션 기반 질의응답과 문서 범위 확장 (FR-04, FR-06, FR-09)
  - [x] 질문 입력·문서 저장·면허 선택·요약 선행 여부 처리
  - [x] 최근 대화 맥락을 사용한 Q&A, 근거 없는 답변 방지 프롬프트
  - [x] 운전면허 갱신·연금 신청·건강검진 3종 저장/분류 테스트
  - [x] 초기 백엔드 Git 업로드 (feat/backend-core)
  - [x] 기존 단독 개발 폴더에서 팀 저장소 backend로 작업 경로 통일
- [x] Step 9 — 응답 정확성 및 출력형식 개선 구현 (FR-05~09)
  - [x] LLM JSON 응답 형식 검증 및 실제 근거 ID 검증
  - [x] 숫자·금액·날짜·조건 검증 모듈 및 단위 테스트
  - [x] 근거 부족, 생성 실패, 검증 실패 등 안전한 안내 분기
  - [x] 요약/채팅 화면용·음성용 응답 필드 구성
  - [x] 요약 및 복합 검증 테스트 파일 추가, 사용자 터미널 테스트 통과 보고
  - [x] 잘못된 사진 수량 질문에 대한 validation_failed 응답 확인
  - [ ] 최신 화면·음성 필드 일관성 전체 검증
  - [ ] 문서 3종 Swagger 회귀 테스트 및 모든 예외 경로 최종 확인 (시간상 보류)
- [x] Step 10 — PostgreSQL 공식 문서 저장 (FR-10)
  - [x] 기존 money_rehearsal과 분리된 다정이용 DB 연결
  - [x] SQLAlchemy 모델과 DB 연결 모듈 구성
  - [x] Alembic 초기 마이그레이션 (f0712cd2aecb)
  - [x] documents, document_items, alembic_version 테이블 확인
  - [x] 공식 문서 등록·조회 API 및 서비스 구현
  - [x] 공식 문서 저장 관련 테스트 통과 보고
  - [x] feat/backend-validation 원격 푸시 확인 (0da7a4e)

## 3. 남은 작업 (미완료)

### Step 11 — B 공식 RAG v4.3 실제 연동 (FR-11)
- [ ] Step 11-1: 통합 브랜치 생성 및 B 내부 ZIP 해시·데이터 74개·오프라인 어댑터 확인
- [ ] Step 11-2: 고정 커밋/모듈·Python·의존성 확인, 기존 backend 환경과 충돌 검사
- [ ] Step 11-3: 촬영 문서 우선 검색 정책, 질의 분리, 세 종류의 domain 매핑 및 연금 제도 불일치 처리
- [ ] Step 11-4: 워커별 인덱스 라이프사이클과 동기 호출 관리, 허용된 비식별 질의에만 전송 승인
- [ ] Step 11-5: packet/record·근거 ID·정확한 출처/조건/변경 메타데이터 연동; PostgreSQL 매핑 합의
- [ ] Step 11-6: 공식 단독·촬영 단독·복합·부분 답변 및 근거 부족/검색 기술 오류 분리 처리
- [ ] Step 11-7: 실제 인용 근거로 기존 검증을 보완하고 변경 정보 강조(실제 채택 주장에 한정)
- [ ] Step 11-8: 버전·개인정보·권한·세션 변경·지역/연도 불일치 통합 테스트 및 커밋

B 전달 자료: Gate3D_official_C_v43_INTERNAL.zip, feat/rag의 b_official, 고정 커밋 d5d5d92d0d9703563326d16cf8315db2ba70874f. 가이드 수신 및 ZIP 확보는 사용자 보고 기준이며 로컬 검증·호출은 아직 확인되지 않았다.

### Step 12 — A/B/C/D 통합 및 마무리 (FR-12)
- [ ] A 최종 OCR JSON으로 세 문서 수신 및 불명확 항목 처리 검증
- [ ] D와 화면 표시·음성 문장·오류 상태·출처 표시 계약 확정
- [ ] 문서 교체/종료 시 이전 응답·TTS 취소 및 세션 검증
- [ ] Swagger 전체 회귀 테스트, RAG 적용 전후 답변 품질·응답 시간 비교
- [ ] 실제 출처·수치·날짜·적용 조건에 대한 사람 검토
- [ ] 인증·시크릿·데이터 보존·로그 정책 및 운영 위험 점검
- [ ] README/실행환경/환경변수 예시 업데이트, 사용자 승인 후 PR

## 4. 변경 대상 및 관련 파일 (이력상 확인된 파일 중심)
| 영역 | 파일 |
|---|---|
| 서버·설정 | backend/app/main.py, config.py, services/npu.py |
| OCR | app/schemas/document.py, routers/document.py |
| 요약 | app/schemas/summary.py, routers/summary.py, services/summary.py |
| 세션·질문 | app/schemas/session.py, schemas/chat.py, routers/session.py, services/session.py, services/chat.py |
| 임시 RAG | app/routers/rag.py, schemas/rag.py, services/rag.py, data/mock_knowledge.json |
| 검증 | app/services/validation.py, numeric_validation.py, date_validation.py, condition_validation.py |
| PostgreSQL | app/database.py, models/document.py, models/__init__.py, routers/official_document.py, schemas/official_document.py, services/official_document.py |
| 마이그레이션 | alembic.ini, alembic/env.py, alembic/versions/f0712cd2aecb_create_official_document_tables.py |
| 테스트 | test_validation.py, test_numeric_validation.py, test_date_validation.py, test_condition_validation.py, test_combined_validation.py, test_summary_validation.py, test_official_document.py |
| 배포·형상 | requirements.txt, .env.example, .gitignore |

경로는 backend 기준(첫 행 제외). 목록은 사용자에게서 공유된 코드·Git 상태를 기반으로 하며 최신 리포지토리 전체를 실사한 결과는 아니다.

## 5. 진행 기준
- 체크된 항목: 구현 및 사용자 확인 이력이 있는 범위. 모든 경우의 정확도나 배포 준비 완료를 의미하지 않는다.
- Step 5와 Step 9 상위 체크는 초기 검색과 검증 구현 완료를 의미하며, 명시된 미완료 하위 작업은 계속 추적한다.
- 다음 개발 시작점: Step 11-1. 기존 코드 변경 전에 현재 브랜치 상태와 B ZIP을 확인한다.
