# process-task-list.md — 단계별 실행·테스트·승인·커밋
> 다정이, 말벗 / C 백엔드 / 기준 2026-12-30

## 1. AI와 개발자가 지켜야 할 실행 규칙
1. create-prd.md와 generate-tasks.md를 읽고 다음 미완료 하위 작업 하나를 선택한다.
2. 구현 전에 변경 목적·파일·예상 동작·테스트 방법을 제시한다. 불명확한 요구사항은 확인하기 전 임의로 채우지 않는다.
3. 작업 범위 안에서 변경한다. 기존 API 및 다른 팀의 모듈을 무단으로 덮어쓰지 않는다.
4. 관련 테스트를 수행하고 실제 결과와 변경 사항을 보고한다. 테스트하지 않았으면 미검증이라고 표시한다.
5. 사람이 결과를 검토하고 승인한 후에만 해당 체크박스를 완료한다. 실패하면 같은 작업에서 원인을 수정하고 다시 테스트한다.
6. 의미 있는 작업 단위가 완료되면 변경 범위 및 민감정보 포함 여부를 확인하고 커밋한다. 다음 작업은 승인 후 진행한다.
7. 통합 테스트가 보류되더라도 보류 사유와 재개 조건을 명시한다. 과거 작업에 대해서는 실제 남은 로그만 기록하며 승인·테스트 기록을 소급해 지어내지 않는다.

## 2. 이전 개발·검증 기록
| 단계 | 작업 및 검증 결과 | 상태 |
|---|---|---|
| 1~2 | 서버 /docs 접근, 모델 목록 조회·답변 생성. NPU 404/502 오류 해결 과정 확인 | 사용자 확인 |
| 3 | items 필드 누락 시 422 발생. 올바른 입력으로 정상 처리 확인 | 사용자 확인 |
| 4~5 | 문서 요약 및 초기 검색 테스트 진행, 사용자 통과 보고 | 사용자 확인 |
| 6~7 | 세션 ID, 문서 저장, 면허 선택, 요약 흐름 테스트 | 사용자 확인 |
| 8 | 테스트 질문 정상 응답, 문서 3종 정상 저장·분류 보고 | 사용자 확인 |
| 9 | JSON·근거 검증 6개 PASS 로그 및 후속 터미널 테스트 성공 보고; 사진 3장 질문 validation_failed 확인 | 단위 검증 확인; 최종 Swagger 보류 |
| 10 | 공식 문서 마이그레이션 확인, 테이블 3개 확인, 공식 저장 관련 테스트 통과 보고 | 사용자 확인 |
| 10 종료 | Git log에 현재 원격 브랜치와 동일한 커밋 확인 | 푸시 확인 |
| 11~12 | B 가이드·ZIP 수신, 실제 연동 및 전체 통합 검증 전 | 미완료 |

### 2.1 직접 공유된 검증 근거
test_validation.py 출력:
- PASS 정상 답변
- PASS 존재하지 않는 근거
- PASS 근거 없는 성공 답변
- PASS 정상적인 근거 부족 답변
- PASS 빈 답변
- PASS 잘못된 JSON
- 모든 검증 테스트 성공!

Swagger 사례: ‘사진 3장 가져오라고?’ 질문에 status=validation_failed, source_ids=[] 및 안전 안내 반환. 수치 검증이 비정상 답변을 차단한 흐름의 사례이며, 이 로그 하나로 실제 올바른 준비물 안내까지 검증됐다고 볼 수는 없다.

DB 마이그레이션: f0712cd2aecb (create official document tables). documents, document_items, alembic_version 확인 보고. 공식 문서만 저장하는 제약, 항목 FK 및 (doc_id, original_item_id) 유일성 제약 포함.

### 2.2 커밋 기준점 (확인된 Git 로그)
```text
0da7a4e (HEAD -> feat/backend-validation, origin/feat/backend-validation) feat: implement backend validation and PostgreSQL official document storage
```
초기 브랜치 feat/backend-core의 사용 이력은 있으나 커밋 해시는 확인되지 않았다. 최신 기준점의 GitHub 푸시는 사용자 출력 기준으로 확인됐으며 main 병합 여부는 확인되지 않았다.

## 3. 회귀 테스트 실행 가이드
VS Code 터미널에서 팀 저장소 기준:
```bash
cd ~/Desktop/TeamProject/backend
source .venv/bin/activate
python --version
python -m compileall -q app
python test_validation.py
python test_numeric_validation.py
python test_date_validation.py
python test_condition_validation.py
python test_combined_validation.py
python test_summary_validation.py
python test_official_document.py
```
위 명령은 기존 파일 목록 기반 재실행 가이드로, 이 문서 작성 시 새로 실행한 결과가 아니다. DB 테스트는 개발 전용 다정이 DB를 사용하고 실제 데이터 변경·정리 여부를 먼저 확인한다.

서버 실행:
```bash
python -m uvicorn app.main:app --reload
```
Swagger: http://127.0.0.1:8000/docs . 이미 서버가 실행 중이라면 중복 실행하지 않는다. --reload로 메모리 세션이 초기화될 수 있으므로 신규 세션으로 시작한다.

| 테스트 | 기대 결과 |
|---|---|
| 상태 확인 | GET /health 정상 응답 |
| 정상 OCR / 필수 항목 누락 | 정상 저장 / 422 입력 검증 |
| 모든 OCR 항목 unclear | 요약 근거 부족·재촬영 안내 |
| 운전면허 / 면허 미선택 | 선택 전 요약·질문 제한, 선택 후 해당 면허 근거만 사용 |
| 연금·건강검진 | 면허 선택 강제 없이 각 문서 요약·질문 |
| 정상 요약/질문 | 유효한 근거 ID, 금액·날짜·조건 보존 |
| 숫자·날짜·조건 오류 | 검증 실패 또는 확인 불가 안내 |
| 근거 없음 | no_evidence, 근거 ID 없음 (채팅) |
| LLM 통신·형식 오류 | 생성/검증 실패 상태 및 안전한 안내 |
| 화면·TTS | 같은 사실을 표현하고 읽지 못한 내용의 경고 누락 방지 |
| 공식 문서 저장·조회 | 공식 문서만 저장, 관계 및 원본 항목 ID 보존 |
| 공식 검색 오류/권한 오류 | 기술 오류와 근거 부족 구분, 무효 세션 결과 폐기 |

Swagger 단계별 순서는 /session 생성 → /session/{session_id}/document 저장 → 운전면허일 때 /session/{session_id}/license 선택 → 요약 → /session/{session_id}/chat 질문 → 세션 조회. 정확한 최신 요약 URL, 요청 바디 및 HTTP 응답은 Swagger/OpenAPI 기준으로 확인한다.

## 4. 다음 작업 실행 절차 — Step 11-1
### 4.1 사전 확인
```bash
cd ~/Desktop/TeamProject
git status
git branch --show-current
git log -1 --oneline
```
깨끗한 작업 트리와 intended base(feat/backend-validation)를 확인한 뒤 통합 브랜치를 새로 만든다. 이미 만들었다면 중복 생성하지 않는다.
```bash
git switch -c feat/backend-rag-integration
```

### 4.2 B 패키지 확인 (macOS 예시)
ZIP 경로는 실제 저장 위치에 맞춰 변경한다. 팀 저장소 바깥의 새 폴더에서 압축을 푼다.
```bash
cd ~/Downloads
shasum -a 256 Gate3D_official_C_v43_INTERNAL.zip
```
기대 SHA256: 30de65e961600573967d70dca31fcb76a7c55758f292655c966e1d3e517b4db8. 불일치하면 실행하지 않고 B에 확인한다.
```bash
# 해시 일치 및 대상 폴더가 새 디렉터리임을 확인한 후
unzip -q Gate3D_official_C_v43_INTERNAL.zip -d ~/Desktop/B-v43
cd ~/Desktop/B-v43/b_official
uv sync --locked --no-dev --python 3.12.16
uv run --locked --no-dev --no-env-file python verify_data.py
uv run --locked --no-dev --no-env-file python smoke41.py
```
기대 결과: 74 verified / v4.3 offline adapter OK. uv 설치 여부 및 팀 제공 환경 호환성을 먼저 확인한다. 이 두 검사는 API 키 없이 실행 가능하다고 B 가이드에 명시되어 있다. 실제 결과 확인 후 Step 11-2로 진행한다.

### 4.3 이후 통합 시 준수 사항
- B의 b_official과 기존 C의 rag 코드를 무단 대체하지 않고 어댑터 경계에서 연결.
- B 가이드의 api.opened(data_dir, qdrant=True) 워커별 라이프사이클, search 호출 및 compact=True(v4.3) 사용. 실패 요청을 자동 버전 재전송하지 않음.
- current/rights/authorize/authorize_batch 콜백을 실제 세션·권한·요청 검사에 연결하고 무조건 True 금지. 승인된 비식별 질의만 임베딩 API로 전송.
- domains: driving_license / basic_pension / health_screening. 국민연금과 기초연금 혼용 금지.
- packet과 record를 절별로 보존, scope_conflict 근거 제외, 필요한 경우 deferred_ids 대조. 후보 없음만으로 제도 부재 단정 금지.
- 출처(title, agency, url, page, section), representation, parts, structured, change_meta 보존. 실제 인용 주장에만 변경 강조.
- 숫자·날짜 검출과 근거 ID 검사를 사실 검증의 완전한 대체로 삼지 않는다. 의무 주체, 예외, 적용 범위도 대조.
- 사용자/세션/문서/질문이 바뀌었으면 이전 응답 폐기, D와 TTS 취소 연동.

## 5. 작업 완료 및 Git 절차
```bash
cd ~/Desktop/TeamProject
git status --short
git diff
git check-ignore -v backend/.env
# 검토한 변경 파일만 선별하여 git add
git diff --cached --stat
git diff --cached --name-only
# 스테이징 내용에 비밀값/개인정보가 없는지 검토 후 커밋
```
예시 커밋(해당 기능 실제 구현 및 승인 후):
```bash
git commit -m "feat: 공식 RAG 검색 어댑터 연동"
git push -u origin feat/backend-rag-integration
```
- feat: 기능 추가, fix: 오류 수정, refactor: 외부 동작 변경 없는 구조 개선, docs: 문서 변경, test: 테스트 변경.
- 내부 ZIP, b_official/data, 인증정보, 실제 촬영 자료, 로그 및 독립 평가 자료는 커밋하지 않는다.
- 원격 업로드와 main 병합은 다르므로 PR 검토 여부를 별도로 확인한다.
- 3-file system 문서 자체를 팀 저장소에 추가하는 경우 예: docs/backend/ 아래 보관하고 docs: 백엔드 개발 요구사항 및 작업 기록 정리 커밋 사용.

## 6. 앞으로 사용할 작업 기록 양식
| 기록 항목 | 내용 |
|---|---|
| 작업 ID | 예: Step 11-1 |
| 목적 / 변경 파일 | 실행 전 작성 |
| 테스트 명령 / 기대 결과 | 실행 전 작성 |
| 실제 결과 | PASS / FAIL / 미실행 및 근거 |
| 사람 검토 | 승인 / 수정 필요 / 보류 |
| 커밋 | 실제 해시 / 아직 미커밋 |
| 남은 위험 | 미검증 사항 및 후속 작업 |

기록 원칙: 이 문서는 과거 대화의 개발 및 테스트 보고를 재구성한 것이다. 실제 코드를 새로 실행하거나 Git 서버를 독립적으로 검증하지 않았고, 각 과거 세부 커밋·승인을 임의 생성하지 않았다.
