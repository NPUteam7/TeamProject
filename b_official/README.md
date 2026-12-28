# 내일 통합용 B 공식 검색 · v4.1

## 선택

v4의 66개 Dense Top-3와 관련 조항을 그대로 보존한다. v4.1은 두 층으로 반환한다. 서버의 record는 v4 전체 근거, packet은 C의 검토를 돕는 축약본이다. 검토 편의를 위해 우선 목록을 쓰되 예외나 중요 근거가 불명확하면 반드시 같은 절의 원래 후보를 확인한다. 실험에서 복수 정답 중 직접 관련 근거 하나도 우선 목록에서 빠졌다. 자동 차단 필터로 쓰지 않는다. 장애 시 v4의 example_c.retrieve를 직접 사용한다. 송신 후 실패한 요청을 다른 경로로 재시도하지 않는다.

## 설치

1. 코드와 자료가 함께 있으면 압축 해제한 b_official에서 시작한다. Git으로 코드를 받았다면 팀 내부 ZIP의 b_official/data만 같은 위치에 복사한다. data는 의도적으로 Git에서 제외한다. 폴더를 중첩하거나 다른 버전의 파일을 섞지 않는다. 공식 원문 전체, 구 Qdrant, 별도 정제 폴더, 과거 실험은 필요 없다.
2. 아래 명령으로 독립 설치한다. Python 3.12.16, uv, httpx 0.29.0, pydantic 2.14.4, qdrant-client 1.21.0, lxml 6.2.1, pymupdf 1.28.2로 확인했다. 패키지 설치용 네트워크 또는 동일 캐시가 필요하다.

```powershell
uv sync --locked --no-dev
uv run --locked --no-dev --no-env-file python verify_data.py
uv run --locked --no-dev --no-env-file python demo.py
uv run --locked --no-dev --no-env-file python smoke41.py
```

3. data/manifest.json SHA256은 cf1807777f4d07063865d92875ec029e3430d6b819986b90552729cf4fa6965f 이다. snapshot.json은 정제 근거·한글 출처·위치·표·산식·변경 메타데이터, cosine.f64는 동일 순서의 66×4096 정규화 벡터다. verify_data.py가 세 파일의 연결을 확인한다. 원문은 출처 검수와 재구축에만 필요하다. 변경 시 새 스냅샷·벡터·manifest와 코드 핀을 묶어 별도 릴리스로 검증하며 이전 세트는 보관한다.
4. C의 backend 폴더와 별도인 b_official/을 모듈 탐색 경로로 추가하거나, C의 선택에 따라 그 안의 dajeongi_knowledge 패키지를 설치 경로에 넣는다. 구 rag 이름과 C app.services.rag를 덮어쓰지 않는다. C의 pyproject.toml, uv.lock, requirements.txt는 유지한다. 독립 환경에서 먼저 확인한 뒤 C 환경 복사본에 B의 직접 의존성만 병합하고 잠금 재계산·서버 테스트를 진행한다. C의 httpx2와 B의 httpx는 import 이름이 달라 별도 확인한다. 통합 환경의 해석 결과가 충돌하면 기존 C 환경에서 강제 업그레이드하지 않는다.

## 호출 순서

- C의 FastAPI lifespan 시작 시 api.opened(절대경로, qdrant=True)를 워커별 한 번 열고 종료 시 닫는다. 동기식 검색은 C의 스레드 풀에서 실행한다. 사용자를 인증한 후 촬영본만으로 충분하면 공식 검색을 생략한다.
- C가 질문을 절별로 나누고 공유 주어, 지역, 시점, 적용 대상, 부정을 복원한다. ref는 요청 내 고유 ASCII 식별자다. 개인정보·촬영 전문을 제외한다. request.example.json의 형태를 사용한다. 구체적 입력 제한과 출처 필드는 V4_GUIDE.md를 참고한다. focus는 원문에 있는 선택 단서다. 특정 연도만 묻는 경우에만 requested_year를 정수로 지정한다. 복수 연도 비교에 단일 연도를 넣지 않는다. 지역 자체 사업에만 strict_region=true를 사용한다.
- example_c41.search는 C 소유 HTTPS 클라이언트로 학교 Qwen3-Embedding-8B 질의만 송신한다. 실제 외부 호출 위치는 official_v41.batch_adapter → embedding.embed다. 개발 실행권은 소진됐으며 승인되지 않은 데이터 송신은 금지한다. 예제와 smoke41은 서로 다르다. smoke41은 로컬 문서 벡터와 모의 HTTP만 쓴다.

```python
from example_c41 import search, map_one_clause
record, packet = search(index, clauses, as_of=on, current=current,
    rights=rights, authorize=authorize, authorize_batch=authorize_batch,
    client=client, batch_size=1)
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
