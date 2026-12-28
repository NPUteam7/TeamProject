# B 공식 검색 통합판 v4.3 · 74개 저장 근거

## 추천 연결 설정

- 기존 example_c41.search 호출에 **compact=True**를 지정한다. 응답 버전은 b74-4.3이다. 인자를 생략하거나 False를 지정하면 검증된 b74-4.2 동작을 유지한다. 요청 전 서버 설정에서 하나를 고른다. 실패 후 다른 설정으로 다시 보내지 않는다.
- 데이터는 b74-portable-4.2를 그대로 쓴다. Git만 받은 경우 내부 ZIP의 data 세 파일이 필요하다. 기존 v4.2의 동일 지문 데이터도 허용한다. 재색인, 신규 문서 임베딩, 재정렬 서버와 추가 패키지는 필요 없다.
- 승인된 질문 절마다 Dense 3개와 허용된 연결 근거를 record에 보존한다. 단서를 전달했고 1·2위 간격이 2·3위보다 크면 선두와 단서가 있는 후순위 및 연결 근거를 우선 확인한다. 그 외에는 기존 우선 목록을 유지한다. 단일 점수 기준으로 제거하지 않는다.
- C는 ref로 절과 결과를 연결한다. query에 주어·지역·원래 시점과 숫자·부정·대상 조건을 남긴다. 대명사의 지시 대상이 불확실하면 임의로 대상을 정하지 않는다. 원문에 대응하는 focus를 전달하고, 확신할 수 없으면 비워 둔다. compact일 때 unmatched_focus_indices는 해당 절 focus 중 우선 목록에 문자 그대로 나타나지 않는 단서의 0부터 시작하는 위치다. 동의어·띄어쓰기 차이도 포함한다. 빈 목록은 의미가 충족됐다는 판정이 아니다.
- 교재 수령 방법이 안내돼도 재발급 비용은 확인되지 않을 수 있다. 근거를 항목마다 직접 대조하고, 부족하면 같은 record의 deferred_ids 해당 후보를 재검토한다. 명시적 scope_conflict는 제외한다. 판단이 불분명하면 확인이 필요한 항목만 제한한다. 단계별 목록을 합쳐 다른 절의 근거로 전용하지 않는다.
- 세션·권한 오류 시 결과를 폐기하고 새 요청을 기다린다. 송신·형식·지문 오류는 기술 오류로 구분하고 근거 부족으로 기록하지 않는다. NPU 호출은 C 서버에서 승인한 비식별 질의 임베딩만 수행한다. 질문 재작성 LLM, 생성, 검증은 B에 없다.

## C 연결 순서

1. 팀 내부 ZIP을 새 폴더에 풀고 b_official로 이동한다. Git만 받은 경우 **동일 릴리스**의 b_official/data 폴더를 통째로 넣는다. 데이터는 Git에 없다. v4.1의 66개 파일 세트와 섞지 않는다.
2. Python 3.12.16과 uv에서 아래 명령을 실행한다. 설치에는 휠 캐시 또는 패키지 저장소 연결이 필요하다. 세 검사에는 API 키가 필요 없다.
```powershell
uv sync --locked --no-dev
uv run --locked --no-dev --no-env-file python verify_data.py
uv run --locked --no-dev --no-env-file python demo.py
uv run --locked --no-dev --no-env-file python smoke41.py
```
3. example_c41.search, map_one_clause, 기존 예제 이름과 v4.1 호출 순서를 유지했다. compact=True이면 b74-4.3, 기본값은 b74-4.2, 저장소는 b74-portable-4.2다. C의 버전 문자열 검사를 확인한다. 기존 백엔드에 pyproject.toml이나 uv.lock을 덮어쓰지 않는다. 동기 호출은 FastAPI 이벤트 루프 밖에서 실행한다.
4. C는 승인된 질문 절에 분야·공유 맥락·필요한 적용 범위를 남긴다. 개인 정보와 촬영 원문은 공식 질의에 넣지 않는다. 지역 사업만 필요한 경우 정확한 region과 strict_region=true를 함께 보낸다. 질의가 전국 기준이면 지역 근거를 쓰지 않는다. 기관별 안내와 전국 기준이 함께 오면 어느 쪽이 어떤 조건을 지지하는지 구분한다.
5. 전체 record와 우선 packet은 C의 검토용이다. 제도, 행위 주체, 대상, 단위, 시점, 예외, 인용을 대조한다. 날짜나 비용이 비슷하더라도 요청 대상이 다르면 답변을 확정하지 않는다. 과거판이나 장래 기준을 임의로 복원하지 않는다. 근거가 없는 항목만 별도로 확인 안내한다. 제출 직전, 음성 재생 전 세션 일치를 확인한다.

## 이번 버전의 자료 계약

- 66개 보존 + 복지부 FAQ 첫 문답 범위 1개 + 고시 별표 1의 일반검진 관련 단위 7개. 구 FAQ 전체는 과거 자료로 남고 검색에서 제외된다. 새 FAQ는 해당 연도 문서의 안내 수단에만 쓴다. 과거 이력관리 제도를 뒤섞지 않는다. 74개는 저장 개수이며 권리, 일자, 지역 및 적용 대상에 따라 실제 후보 수가 더 적다.
- 표의 content는 검색용 재구성이다. structured에 단위와 열·행, parts에는 원표의 페이지별 위치와 추출 구간, reading.parent_section에는 상위 범위를 남긴다. rect960은 페이지 너비를 960으로 환산한 좌상단 기준 직사각형이다. 서로 다른 행을 이어 읽지 않는다. quote는 레이아웃 추출 결과라 다른 셀이나 문장 조각이 포함될 수 있다. reconstructed는 직접 인용으로 표시하지 않는다. 행별 적용 대상·주기·예외를 우선 검토하고 필요한 경우 원표를 확인한다. 수가가 개인 청구액이라고 단정하지 않는다. 검사별 안내를 개인 진단이나 복약 지시로 확대하지 않는다.
- 제도 변경 알림 정책은 그대로다. 수집·게시일로 개정일을 추정하지 않는다. 변경이 검색됐다는 이유만으로 표시하지 않는다. 실제 승인 주장에 연결한 변경만 사용한다.
- Dense Top-3 및 허용된 연결 조항을 유지한다. 우선 목록은 행 단위 확인을 돕고, 다른 근거가 필요하면 같은 절의 전체 후보를 확인한다. C가 최종 생성과 검증을 담당한다. 대체 경로는 기존 v4.2 ZIP 전체를 별도 폴더에서 여는 것이다. 이전 코드만 새 데이터에 붙이거나 송신 실패 후 몰래 재요청하지 않는다.
- 데이터 지문은 아래 설치 안내를 따른다. 내부 ZIP·data·실험 산출물을 공개 Git에 올리지 않는다. 사용자 질문과 개인정보를 로그에 남기지 않는다.

# 내일 연결 규격 · v4.1 호환

## 선택

v4의 Dense Top-3와 관련 조항 보충을 유지한다. v4.3도 두 층으로 반환한다. 서버의 record는 v4 전체 근거, packet은 C의 검토를 돕는 축약본이다. 검토 편의를 위해 우선 목록을 쓰되 예외나 중요 근거가 불명확하면 반드시 같은 절의 원래 후보를 확인한다. 실험에서 복수 정답 중 직접 관련 근거 하나도 우선 목록에서 빠졌다. 자동 차단 필터로 쓰지 않는다. 장애 시 v4의 example_c.retrieve를 직접 사용한다. 송신 후 실패한 요청을 다른 경로로 재시도하지 않는다.

## 설치

1. 코드와 자료가 함께 있으면 압축 해제한 b_official에서 시작한다. Git으로 코드를 받았다면 팀 내부 ZIP의 b_official/data만 같은 위치에 복사한다. data는 의도적으로 Git에서 제외한다. 폴더를 중첩하거나 다른 버전의 파일을 섞지 않는다. 공식 원문 전체, 구 Qdrant, 별도 정제 폴더, 과거 실험은 필요 없다.
2. 아래 명령으로 독립 설치한다. Python 3.12.16, uv, httpx 0.29.0, pydantic 2.14.4, qdrant-client 1.21.0, lxml 6.2.1, pymupdf 1.28.2로 확인했다. 패키지 설치용 네트워크 또는 동일 캐시가 필요하다.

```powershell
uv sync --locked --no-dev
uv run --locked --no-dev --no-env-file python verify_data.py
uv run --locked --no-dev --no-env-file python demo.py
uv run --locked --no-dev --no-env-file python smoke41.py
```

3. data/manifest.json SHA256은 109c0225729bbd3a7f74f5564b32bc1aa30eb51f6ad37494f4157c71b99512c5 이다. snapshot.json은 정제 근거·한글 출처·위치·표·산식·변경 메타데이터, cosine.f64는 동일 순서의 74×4096 정규화 벡터다. verify_data.py가 세 파일의 연결을 확인한다. 원문은 출처 검수와 재구축에만 필요하다. 변경 시 새 스냅샷·벡터·manifest와 코드 핀을 묶어 별도 릴리스로 검증하며 이전 세트는 보관한다.
4. C의 backend 폴더와 별도인 b_official/을 모듈 탐색 경로로 추가하거나, C의 선택에 따라 그 안의 dajeongi_knowledge 패키지를 설치 경로에 넣는다. 구 rag 이름과 C app.services.rag를 덮어쓰지 않는다. C의 pyproject.toml, uv.lock, requirements.txt는 유지한다. 독립 환경에서 먼저 확인한 뒤 C 환경 복사본에 B의 직접 의존성만 병합하고 잠금 재계산·서버 테스트를 진행한다. C의 httpx2와 B의 httpx는 import 이름이 달라 별도 확인한다. 통합 환경의 해석 결과가 충돌하면 기존 C 환경에서 강제 업그레이드하지 않는다.

## 호출 순서

- C의 FastAPI lifespan 시작 시 api.opened(절대경로, qdrant=True)를 워커별 한 번 열고 종료 시 닫는다. 동기식 검색은 C의 스레드 풀에서 실행한다. 사용자를 인증한 후 촬영본만으로 충분하면 공식 검색을 생략한다.
- C가 질문을 절별로 나누고 공유 주어, 지역, 시점, 적용 대상, 부정을 복원한다. ref는 요청 내 고유 ASCII 식별자다. 개인정보·촬영 전문을 제외한다. request.example.json의 형태를 사용한다. 구체적 입력 제한과 출처 필드는 V4_GUIDE.md를 참고한다. focus는 원문에 있는 선택 단서다. 특정 연도만 묻는 경우에만 requested_year를 정수로 지정한다. 복수 연도 비교에 단일 연도를 넣지 않는다. 지역 자체 사업에만 strict_region=true를 사용한다.
- example_c41.search는 C 소유 HTTPS 클라이언트로 학교 Qwen3-Embedding-8B 질의만 송신한다. 실제 외부 호출 위치는 official_v41.batch_adapter → embedding.embed다. 개발 실행권은 소진됐으며 승인되지 않은 데이터 송신은 금지한다. 예제와 smoke41은 서로 다르다. smoke41은 로컬 문서 벡터와 모의 HTTP만 쓴다.

```python
from example_c41 import search, map_one_clause
record, packet = search(index, clauses, as_of=on, current=current,
    rights=rights, authorize=authorize, authorize_batch=authorize_batch,
    client=client, batch_size=1, compact=True)
# record는 요청별 서버 메모리에서만 유지한다.
# C의 기존 DTO로 옮길 때만 필요한 보조 함수다.
rows = map_one_clause(record, packet, clauses[0]["ref"], doc_ids=doc_ids,
                      as_of=on, current=current, rights=rights)
```

- current()는 인증·세션·문서·turn이 아직 유효한지, rights(id)는 근거 이용권, authorize(row)는 비식별 질의별 전송 적격성, authorize_batch(request)는 실제 본문·모델·해시·호출 상한을 확인한다. 모두 서버가 직접 제공하고 True일 때만 허용한다. 마지막 인자는 body, sha256, bytes, members를 받는다. 주소는 https://endpoint.access.furiosa.dev/v1/ 이며 인증은 서버에서만, 재시도와 리다이렉트는 끈다. 서로 다른 사용자나 turn을 묶지 않는다. 배치 기본 1, 동일 요청 내 선택 2다. 한 묶음 거절·실패 시 더 보내지 않는다. 중간 오류에 대한 재호출은 금지한다. 요청별 벡터는 함수가 반환되면 재사용하지 않는다.
- response.example.json은 형태 예시용 축약 모의 데이터다. record의 rank/linked/ids는 전체 반환, scores는 절별 실제 코사인 값이다. priority_ids는 우선 검토, matched_ids는 단서가 있는 우선 후보, review_ids는 나머지 검토 대상, scope_conflict는 표가 요청 연도를 포함하지 않는 등 명확한 범위 불일치다. packet의 deferred_ids는 전체에서 추가로 대조할 후보이며 packet의 해당 절 본문에서는 생략된다. 여러 절에서 같은 ID를 쓸 때에는 반드시 ref별 ids를 대조한다. check_needed와 no_candidates를 문서 전체 정보 부재로 해석하지 않는다. 포괄적인 의미 분류나 자동 생성·전달 권한은 없다.
- 현재 C 참고 브랜치의 RetrievedChunk는 chunk_id, doc_id, title, text, source_type, source_url, doc_year, page, score를 받는다. map_one_clause는 C 서버가 확인한 근거별 문서 ID 매핑을 요구한다. 임의 ID를 만들지 않는다. doc_year는 작성 연도가 확인되지 않아 None, 기준연도와 시행일은 원래 메타데이터에 남긴다. 복수 절, 발췌의 재구성 여부, 기관, 적용 시점, 예외, 변경 정보는 평면 DTO만으로 보존되지 않는다. C 서버 측 원래 결과를 유지한다. SearchRequest.question과 top_k만으로는 B 호출에 필요한 분야와 절 정보가 없으며 현재 B 검증 설정은 K=3으로 고정이다. 기존 success/no_evidence에 제한·기술 오류를 덮어쓰지 않는다. 공통 계약은 팀 협의 대상이다.
- D 변경 강조는 V4_GUIDE.md와 demo.py처럼 C가 최종 승인한 주장의 실제 change_uses에만 연결한다. 검색된 변경, 게시일 또는 수집일만으로 표시하지 않는다. 시점·경과조치와 예외를 화면 및 음성에 같이 남긴다. 결과 조립과 송출 직전 세션을 다시 검사한다.
- 과거 생성에서 열거 대상을 동시 충족으로, 기관 보관 양식을 사용자 지참 서류로, 일반 통지 원칙을 예외 대상에도 적용한 오류와 인용한 법령명 혼동이 있었다. 본문과 단서, 대상, 의무 주체, 실제 출처 제목을 함께 확인한다. 구조가 맞더라도 뜻이 틀릴 수 있고 자동 검증이 정상 답변도 막을 수 있다. 미확인 항목만 구분하고 안전한 원문 위치를 안내한다. 촬영 자료·생성·검증·응답은 C의 역할이다.

## 내일 확인 순서

- [ ] 팀 내부 공유 권한과 SHA256 확인, 설치 및 두 오프라인 예제 실행
- [ ] C 환경 의존성, 서버별 중복 초기화와 인증·권한 검사, 모의 세션 만료 확인
- [ ] 승인된 범위 내에서 촬영 단독 생략, 공식 단독, 복합·부분, 시점·지역 불일치 확인
- [ ] C 생성 입력에 원래 출처명, 주체, 예외와 보충 조항이 유지되는지 확인
- [ ] D 변경 안내, 화면·TTS 일치, 문서 교체와 이전 오디오 취소, 장애 대체 안내 확인
- [ ] 실제 지연·호출 수와 오류 단계를 기록하고 별도 봉인 평가와 개발 결과를 분리
