독립 실행 v4의 배포용 네임스페이스는 dajeongi_knowledge입니다. 이 폴더의 코드는 데이터가 필요합니다. 별도 팀 내부 ZIP에서 data 폴더만 여기에 놓으세요.

# 다정이 C 통합 가이드 · B 공식 검색 v4

팀 내부 과제용. ZIP 전체와 data/는 공개 저장소에 올리지 않는다. 공단 안내의 권리 유보, 문서별 출처·이용조건은 그대로 유지한다. 인증정보는 C의 서버 비밀 저장소에서만 주입한다. 서버 측 권한과 제3자 제공 범위를 확인하고 허용된 ID만 rights에서 승인한다. 원본 사이트 파일, 개인 촬영본, 평가 문항, 답안, 질의 벡터, 구 DB는 필요 없다.

## 빈 폴더에서 시작

1. ZIP의 SHA256을 B가 별도로 알린 값과 대조한다. 빈 폴더에 압축을 풀고 해당 폴더로 이동한다. Python 3.12.16과 uv를 준비한다. 패키지 설치에는 네트워크 또는 동일 버전 휠 캐시가 필요하다.
2. `uv sync --locked --no-dev` 후 아래 명령을 실행한다. 기존 캐시가 있으면 sync에도 --offline을 붙인다. 잠금 파일·코드·데이터 검사가 실패하면 중단한다.

```powershell
python -c "from dajeongi_knowledge.official_portable import Portable; Portable('data')"
uv run --offline --locked --no-dev --no-env-file python demo.py
```

demo는 문서 벡터 자체로 두 엔진 및 변경 안내 연결을 검사한다. API 호출이나 실제 질문 품질 검사가 아니다. v4 진입점은 dajeongi_knowledge.official_portable과 example_c.py이다. 같은 이름의 rag 패키지가 이미 설치되어 있으면 별도 가상환경을 쓴다. 내부 의존 모듈의 구 실험용 진입점은 사용하지 않는다.

## C 서버에서 사용

```python
from pathlib import Path
from datetime import date
from dajeongi_knowledge import official_portable as api
from example_c import retrieve, changes

# 서비스 시작 때 워커별 한 번 열고 종료 때 닫는다. 실제로는 lifespan에서 관리한다.
with api.opened(Path("data"), qdrant=True) as index:
    # 아래 콜백과 client는 C 서버가 주입한다. now는 적용 기준일이다.
    now = date.today()
    result = retrieve(index, clauses, as_of=now, current=is_current,
                      rights=can_use_id, authorize=allow_send, client=client)
    # C가 근거와 촬영 정보를 구분해 결합하고 생성·검증한 이후에만 호출한다.
    notices = changes(index, result, accepted_claims, as_of=now,
                      recent_days=team_days, current=is_current)
```

- C가 OCR 관계형 DB, 요약·질문 분석, 촬영 근거 결합, 최종 생성·검증·API·TTS를 담당한다. 촬영 정보만으로 충분하면 호출하지 않는다. B는 공식 근거만 반환한다. 동기 호출이므로 C의 비동기 이벤트 루프 밖에서 실행한다. 지원 범위를 벗어나는 질문을 임의 분야로 분류하지 않는다.
- client는 C 소유의 동기 httpx.Client로 base_url=https://endpoint.access.furiosa.dev/v1/ 에 HTTPS 검증, 인증, redirects 및 retries 비활성화를 적용한다. client_adapter의 기본 timeout은 30초다. 요청은 POST embeddings, 모델 furiosa-ai/Qwen3-Embedding-8B, input은 비식별 질의 하나다. 4096차원, 원래 프로필과 동일한 무지시 질의다. 질의별 전송 승인이 필요하며 이 배포는 실호출 승인이 아니다.
- C가 current()에서 사용자·세션·문서·turn 일치, rights(id)에서 발췌별 팀 사용 권리, authorize(row)에서 해당 질의의 외부 전송과 한도를 확인하고 각각 bool을 반환한다. row는 number/domain/clause/sha256이다. 재사용 질의도 승인받는다. C는 개인정보·원문·주소를 제거하고 요청별 ref만 사용한다. B의 단순 패턴 차단으로 비식별을 보장할 수 없다. 세션 교체 시 늦은 결과는 폐기하고 API 응답 직전과 TTS 직전에도 재확인한다. 예외·통신 실패는 기술 오류로 처리하고 임의 재호출하거나 답변 가능으로 바꾸지 않는다.
- 질의 입력은 아래 형식의 리스트다. 예시는 형식 설명용이다. C가 공통 주어, 제도, 지역, 시점, 대상, 부정을 각 절에 남긴다. 원 질문과의 매핑은 C 내부 ref로 유지한다. 같은 호출에서 완전히 같은 전송 본문만 재사용하며 최대 고유 허용 절 수만큼 호출한다. 자료 전문·정답을 넣지 않는다.

```json
[{"ref":"a","domain":"basic_pension","query":"기초연금 신청 창구","focus":["창구"]},
 {"ref":"b","domain":"basic_pension","query":"기초연금 신청 서류"}]
```

- domain은 driving_license/basic_pension/health_screening. 기존 (domain, query) 튜플도 가능하다. focus는 질의에 실제 존재하는 선택적 단서 목록이다. 지역 자료는 region에 정확한 지역명(예: 안성시)이 있을 때만 후보가 된다. strict_region=true는 요청한 지자체 전용으로 전국 자료까지 제외한다. screening_type=general/infant는 명확할 때만 전달한다. infant이면 일반검진 전용 두 발췌를 제외한다. 공통 근거의 적용 대상은 따로 검토한다. C는 적용일을 명시하고 서로 다른 시점은 구분한다. 수집일은 시행일이 아니다. 현행 지식 자동 갱신이나 완전한 과거 시점 검색은 지원하지 않는다.
- 대안으로 api.opened(path)와 api.lookup(..., engine="cosine", embed_once=api.client_adapter(client))를 사용할 수 있다. 나머지 인자는 example_c.py와 같다. Qdrant는 시작 때 data에서 별도 메모리 컬렉션을 만들며 영구 DB나 재임베딩이 필요 없다. 두 엔진 모두 허가 범위를 먼저 제한하고 상위 3개와 허용된 직접 연결 ID를 취한다. 오류 시 몰래 다른 엔진으로 전환하지 않는다.

## 반환과 인용

- clauses[]의 number/ref/domain, rank(실제 상위 ID), linked(추가 ID), ids(합집합), focus_ids, status를 각 질문과 연결한다. evidence[]는 ID당 한 번 반환한다. candidate는 단서 일치, review는 단서 미지정, check_needed는 단서 미발견, no_candidates는 해당 범위 후보 없음, restricted는 전송 제한이다. 단서가 없으면 focus_ids는 참고용 전체 목록이다. result.status의 review/partial_review/check_needed는 검토 우선순위다. 후보나 단서 일치는 정답 보장이 아니며 미일치도 근거 부재 증명이 아니다. generation_authorized와 delivery_authorized는 항상 false다.
- evidence_id를 유지한다. title·agency·url·page·section·parts.location에서 실제 출처를 표시하고, 본문 안 다른 법령명을 출처로 대체하지 않는다. content는 전달문, quote·quote_complete·representation은 인용 구분, parts는 세부 위치다. reconstructed 또는 부분 재구성은 문장 전체를 직접 인용하지 않는다. structured의 location, selector, structured.columns/rows/years/units 또는 formula/footnotes를 함께 확인한다. reading.lines는 content.splitlines() 1기준 구조 표지다. 단독 인용·대상 판정에 쓰지 않는다. 관련 조항의 주체, 예외 및 경과조건을 본문과 함께 확인한다. 미확인 필드는 비워 두며 reference_year와 effective_from, published_at, checked_at은 구분한다.
- change_meta.version_status와 changes[].effective_from, transition 등을 확인한다. 실제 최종 승인 주장에 사용된 변경만 highlights로 전달한다. accepted_claims 예시는 demo.py에 있다. claim_id, status=accepted, evidence_ids 및 change_uses의 evidence_id/change_id가 필요하다. C가 조회 결과 원본을 서버에 유지하며 사용자 입력으로 치환하지 않는다. recent_days=None이면 표시하지 않고 숫자면 시행일로부터 0 이상 해당 일수 미만인 현행 이벤트만 표시한다. 검색만 했거나 게시일만 최근인 경우는 제외한다.
- 구조·출처·숫자 일치로 의미를 승인할 수 없다. B의 과거 보수적 검증은 정상 답변도 막았고 basic은 의미 상충을 놓쳤다. C가 주체·조건·예외·부정·적용 시점과 인용의 지지를 확인한다. 어려우면 확인된 적용 범위를 포함한 원문 위치와 확인 방법만 안내한다. 부분 응답에는 어떤 항목이 미확인인지 밝히고 화면과 음성에서 같은 조건을 유지한다. 실제 C 생성과 사용자 전달은 별도 검증한다.
