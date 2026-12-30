# 다정이 B · 공식 지식 RAG · RC4 최종 개발 후보

[팀장 계획](handbook/task_plan.md) · [설계·오류 사례](handbook/findings.md) · [설치와 진행 상태](handbook/progress.md)

**학교 과제 팀 내부 시험용.** 이 브랜치의 정책은 `b88-4.4-compact-rc4`다. 기존 통합 기준은 RC2다. 팀 서비스 반영 여부와 독립 평가 성능은 아직 확인되지 않았다. 과거 검증에서 남은 적용 범위 혼동은 여전히 해결 대상이다. 운영 자동 전달, 생성 품질 및 팀 E2E 승인은 별도다.

2026-12-30 · 학교 과제 팀 내부 사용. C가 질문을 나누고 B가 공식 근거 후보를 반환한다. C가 촬영 문서와 대조해 생성·검증하고 D로 전달한다. 기존 feat/rag의 74개 배포본은 그대로 사용할 수 있다. RC4는 별도 폴더에 설치한다.

## 1. 코드와 내부 데이터 설치

[feat/rag-final](https://github.com/NPUteam7/TeamProject/tree/feat/rag-final/b_official)에서 실행 코드를 받는다. [3-file-system/B](../3-file-system/B)와 handbook은 같은 문서다. 과거 V4_GUIDE는 이전 버전 참고용이다. 아래 두 방법 중 하나만 선택한다.

**Git 설치**　빈 상위 폴더에 내부 데이터 ZIP을 준비해 아래 명령을 실행한다. 다음 ZIP 설치 블록은 건너뛰고 공통 검사로 이동한다.

```powershell
git clone --single-branch --branch feat/rag-final https://github.com/NPUteam7/TeamProject.git dajeongi-final
if ($LASTEXITCODE -ne 0) { throw 'clone 실패' }
Get-FileHash -Algorithm SHA256 .\Gate3D_C_compact88_RC1_DATA_INTERNAL.zip
# 아래 데이터 SHA256과 일치할 때만 진행
Expand-Archive -LiteralPath .\Gate3D_C_compact88_RC1_DATA_INTERNAL.zip -DestinationPath .\dajeongi-final
Set-Location .\dajeongi-final\b_official
```

**ZIP 설치**

외부 전달받은 SHA256과 Get-FileHash 결과를 각각 비교한 뒤 **비어 있는 새 폴더**에 코드와 내부 데이터 ZIP을 함께 푼다. 기존 팀 RC2는 덮어쓰지 않는다. 데이터 ZIP과 data/는 비공개이며 원본·벡터·키를 Git에 올리지 않는다. 두 ZIP은 b_official/에서 합쳐진다.

```powershell
$dst = '.\compact88-rc4'
if (Test-Path -LiteralPath $dst) { throw '새 경로를 지정하세요' }
Expand-Archive -LiteralPath '.\Gate3D_B_RC4_FINAL_CODE.zip' -DestinationPath $dst
Expand-Archive -LiteralPath '.\Gate3D_C_compact88_RC1_DATA_INTERNAL.zip' -DestinationPath $dst
Set-Location "$dst\b_official"
```

**공통 검사**　b_official 안에서 실행하고, 실패 시 중단한다.

```powershell
uv sync --locked --no-dev --python 3.12.16
uv run --locked --no-dev --no-env-file python check_release.py
uv run --locked --no-dev --no-env-file python verify_data.py
uv run --locked --no-dev --no-env-file python smoke41.py
uv run --locked --no-dev --no-env-file python test_handoff.py
uv run --locked --no-dev --no-env-file python test_rc3.py
uv run --locked --no-dev --no-env-file python test_rc4.py
```

여섯 검사는 외부 API를 사용하지 않는다. 패키지 캐시가 없으면 설치 시 네트워크가 필요하다. smoke41은 문서 벡터 두 개로 응답 인덱스 역순 처리를 검증하는 모의 실행이다. 실제 검색 정확도 측정은 아니다. check_release는 배포 파일만 확인한다. 외부 ZIP 지문과 함께 대조한다.

- Python 3.12.16, httpx, qdrant-client, pydantic, lxml, pymupdf. C의 pyproject.toml·uv.lock은 덮어쓰지 않는다. 분리 환경 확인 후 기존 프로젝트에서는 버전 호환성을 검토한다. b_official만 모듈 경로에 두고 example_c41.__file__과 api.__file__이 같은 RC 폴더에서 왔는지 확인한다. 같은 프로세스에 구·신 패키지를 동시에 import하지 않는다.
- b_official/data/manifest.json에는 b88-portable-4.4-compact-rc1과 ID·지문, snapshot.json에는 카드·구조·변경 이력, cosine.f64에는 88×4096 정규화 벡터가 있다. 원본 및 정제 파일·과거 연구 DB는 필요 없다. 워커별 메모리 Qdrant를 한 번 열고 종료 시 닫는다. 기존 문서 임베딩 호출은 없다.
- compact=True에서 자료 범위를 먼저 제한하고 절별 한 번의 Dense Top-10을 조회한다. 기존 rank는 앞 3개다. record.ids에는 연결 조항과 선택한 추가 카드도 들어간다. packet은 절차·주체·검사별 단서를 대조해 줄인 뒤 필요시 허용된 같은 분야에서 제목과 본문을 확인해 최대 3개를 보충한다. 전체 Top-10을 생성에 쓰지 않는다. 반환 정책은 b88-4.4-compact-rc4다. 하위 retrieve에도 compact=True를 명시한다.
- RC2에서 옮길 때는 기존 폴더를 보존하고 별도 워커로 위 검사를 진행한다. C의 정책 지문 검사가 있으면 신규 워커에서만 변경한다. 복귀 시 지연 응답·음성을 폐기하고 feat/rag-rc2 커밋 0cdba7c66c641cc1763c21d7165425008b1141c1과 기존 데이터를 함께 재개방한다. compact=False는 RC2 복귀가 아니다.
- 복귀하려면 새 요청을 멈추고 기존 요청 및 화면·TTS 대기열을 무효화하고 워커를 닫은 뒤, 원래 Gate3D_official_C_v43_INTERNAL.zip 전체를 다른 폴더에서 시작한다. SHA256 30de65e961600573967d70dca31fcb76a7c55758f292655c966e1d3e517b4db8, 커밋 d5d5d92, compact=True, 반환 b74-4.3. RC4에서 False는 같은 88개의 구 선별 비교용이다. 데이터만 바꾸지 않는다.

**데이터 ZIP SHA256**　`adfc0f865605a43c977d29b239fa7f55d712ce56e70b8cfb4d7e3c5bd7a47cd6`. 기존 88개를 그대로 쓴다. 데이터 버전의 rc1 표기는 정상이다. `release.json`은 코드의 policy와 데이터의 version을 따로 고정한다. Git 체크아웃 시에는 저장소 루트에 내부 데이터 ZIP만 푼다. 종합 인계 ZIP과 Git 코드를 섞지 않는다. C 서버의 프로젝트 루트에 이 폴더의 환경 설정을 복사하지 않는다.

RC1으로 복귀할 때는 같은 데이터 ZIP과 원래 Gate3D_C_compact88_RC1_CODE.zip을 별도 폴더에서 사용한다. 코드 ZIP SHA256은 `01a42e6c9ce7d13fa5984c1f043e6e0951a8470c04d8af07946ac276fb694957`이다. 새 요청을 중지하고 이전 응답을 무효화한 뒤 해당 워커에서 검사한다. `compact=False`로는 정책 버전과 데이터의 일치를 복원할 수 없다.

### RC2에서 바뀐 파일

- 교체용 ZIP은 변경하지 않은 RC2 사본에서만 쓴다. `Gate3D_B_RC4_FINAL_overlay.zip`을 저장소 루트에 적용한다. 기존 통합본에 별도 변경이 있으면 새 폴더에서 대조한다.
- 실행 모듈은 dajeongi_knowledge 안의 official_portable.py, official_v41.py를 교체하고 relevance.py, specificity.py를 추가한다. release.json, 모의 예제·테스트·인계 문서도 함께 사용한다. 기존 example_c41.py, pyproject.toml, uv.lock과 내부 데이터는 유지한다.
- 독립 평가는 팀원 자료 도착과 별도 실행 승인 이후다. 현재는 위의 오프라인 계약 확인까지만 수행한다. 개발용 자료를 정답으로 전달하거나 사용자 승인 없이 모델을 호출하지 않는다.

## 2. C 서버에서의 호출

C는 이미 비식별화한 일반 정보 절만 제공한다. 촬영 문서만으로 충분한 질문, 개인 확정, 서비스 밖 질문은 C가 먼저 분류한다. 질문에 나온 대상·지역·연도와 공유 주어를 각 절에 유지한다. 아래 함수는 서버 콜백과 인증된 httpx.Client를 주입받는 동기 예다. FastAPI에서는 앱 수명 동안 index를 유지하고 작업 스레드에서 호출한다.

```python
from pathlib import Path
import example_c41 as b

def lookup(index, client, on, current, rights, authorize, authorize_batch):
    clauses = [
        dict(ref="when", domain="driving_license",
             query="고령 운전자의 면허 갱신 시기와 경과조치는 무엇인가요?", focus=["갱신", "경과조치"]),
        dict(ref="bring", domain="driving_license",
             query="고령 운전자가 면허 갱신하러 갈 때 준비물은 무엇인가요?", focus=["준비물"])
    ]
    record, packet = b.search(index, clauses, as_of=on, current=current,
        rights=rights, authorize=authorize, authorize_batch=authorize_batch,
        client=client, batch_size=2, compact=True)
    if packet["version"] != "b88-4.4-compact-rc4":
        raise ValueError("release mismatch")
    return clauses, record, packet

# 앱 lifespan에서 다음 컨텍스트를 연다.
# with b.api.opened(Path(b.__file__).parent / "data", qdrant=True) as index:
#     ...
```

- client는 C가 보관한 자격으로 https://endpoint.access.furiosa.dev/v1 에 연결한다. HTTPS 검증 유지, redirect와 retry 해제. 외부 호출은 batch_adapter → embedding.embed → POST embeddings. furiosa-ai/Qwen3-Embedding-8B의 질의만 절별 1~2건 묶음으로 전송한다. 원본 OCR·개인정보·정답은 보내지 않는다.
- current()는 인증된 사용자·세션·문서·현재 질문과 취소 여부를 함께 확인한다. rights(id)는 개별 자료 권한, authorize(row)는 절·분야·본문 지문 및 동의, authorize_batch(request)는 실제 묶음 본문·모델·지문·상한·구성원을 확인한다. 데모의 무조건 허용 함수는 금지한다. 응답 반환·인용·재생 직전에도 유효성을 확인한다.
- domain은 driving_license, basic_pension, health_screening. region은 관할 공식명 그대로, strict_region=True는 해당 지역만 허용한다. 지역 미상은 한정 근거를 제외한다. requested_year는 명시적 연도 열의 충돌만 판정한다. as_of는 실제 기준일이다. 게시일·확인일로 적용일을 만들지 않는다. 연도가 바뀌면 reference_year가 있는 근거의 후보 수가 달라질 수 있다.

### 계약 확인

- [입력 예제](request.example.json)와 [출력 예제](response.example.json)는 두 절의 배열과 응답 구조를 보여준다. 출력은 실제 내부 문서 대신 가상 ID와 필드 예시를 쓴다. `test_handoff.py`는 원문을 출력하지 않고 실제 데이터의 키, 본문, URL, 변경일 대응을 검사한다.
- ref는 한 요청 안에서 고유한 영문·숫자·밑줄·하이픈 1~40자다. query는 비어 있지 않은 UTF-8 4096바이트 이하이고 focus는 선택 필드로 각 원소가 반드시 해당 query에 있는 부분 문자열이어야 한다. C가 보유한 사용자 원문 및 답변과의 대응표는 B에 보내지 않는다. 콜백은 동기식이다. 동시 요청이 같은 전역 권한·세션을 공유하지 않게 한다.
- authorize에는 number, domain, clause, sha256이 온다. authorize_batch에는 members, body, bytes, sha256이 온다. 전자는 **단건** 본문 지문이고 후자는 실제 묶음 전송 지문이다. C는 같은 턴 원본과 전체 전송 허용 범위, 전송량, 허용 모델을 재확인한다. 동일 질의의 벡터 재사용은 해당 호출 안으로 한정된다. 질의의 요청 순서와 모델 응답 index를 매칭한다.
- source별 실제 접근 권한은 C의 신뢰된 설정을 사용한다. 검증용 문서 벡터나 사용자 제출 ID로 권한을 만들지 않는다. `example_c.py`보다 배치·우선 검토 기능이 있는 `example_c41.py`를 사용한다. 기본 계약은 그대로 유지되며 별도 생성 API나 과거 B 검증기 호출은 필요 없다.

## 3. 같은 요청 안에서만 추가 검토

record는 원래 절별 rank, linked, ids, scores, priority_ids와 전체 후보 evidence다. packet은 절별 우선 ids와 그 카드만 모은 검토용이다. priority_ids와 matched_ids, unmatched_focus_indices는 단서다. 미일치가 곧 정보 부재를 뜻하지 않는다. `scope_conflict`에 포함된 근거 ID는 해당 절의 답변 생성에 사용하지 않는다. 빈 목록도 모든 적용 조건이 맞는다는 뜻은 아니다. C는 생성 전에 질문과 근거의 적용 대상·시점·조건·예외·행위 주체를 대조한다. 자동 표시는 명시적 연도 열과 제한된 연령·면허 구분만 다룬다. 운영 현황이나 분야 밖 요청은 C가 먼저 분류한다. 신호가 약하면 빈 우선 목록을 돌려줄 수 있다. 다른 분야로 자동 재검색하거나 보류된 전체 목록을 바로 프롬프트에 넣지 않는다. restricted, no_candidates, check_needed와 전송 오류를 구분한다. 권한 오류나 스냅샷 불일치는 전체 중단하고 로그에 원문·인증정보를 남기지 않는다. 전송 오류를 근거 부족으로 처리하지 않는다.

```python
def inspect_extra(index, bundle, ref, key, on, current, rights):
    clauses, record, packet = bundle  # 서버가 같은 턴에 보관한 원본
    clause, = [c for c in clauses if c["ref"] == ref]
    row, = [r for r in packet["clauses"] if r["ref"] == ref]
    if key not in row["deferred_ids"]:
        raise ValueError("not deferred here")
    return b.deferred_review(index, record, packet, clause, key,
                             as_of=on, current=current, rights=rights)
```

우선 목록으로 요청 행동·대상·단서·예외를 설명할 수 없을 때만 같은 절의 추가 근거를 개별 검토한다. key는 서버가 후보에서 고른다. 다른 요청의 record, 사용자 제출 packet, 다른 절의 근거를 받지 않는다. deferred_review는 원본 대조, 날짜·범위·권한 재검사 후 1개를 검토용으로 반환한다. 자동으로 승격하거나 새 Top-5를 추가하지 않는다. 일반 신청 기준만 확인되면 그 부분만 설명하고 개인 수급 판정·정확한 액수는 별도 확인 대상으로 남긴다. mixed 질문의 개인 절을 삭제한 뒤 모두 답한 것처럼 표시하지 않는다.

## 4. 생성·표시 전 확인

- 카드의 evidence_id, title, agency, url, page, section, scope, effective_from, parts, structured, reading, change_meta를 유지한다. map_one_clause는 우선 근거 평면 매핑용이다. 서버 문서 ID를 쓰며 상세 출처는 원본 카드에 남긴다. representation=reconstructed는 표·산식 또는 요지다. content를 원문 그대로라고 표시하지 않는다. 직접 인용은 실제 해당 원문 부분만 쓴다.
- C는 최종 주장별 실제 지지, 선택과 누적 조건, 의무 주체, 면제 예외, 과거·경과조치 및 촬영 안내의 개인 기한을 대조한다. 검색 결과는 generation_authorized=False, delivery_authorized=False다. 기존 의미 검사 과잉 차단과 기본 검사 의미 오류 통과가 남아 있다.
- 최종 사용한 변경점만 b.api.b.highlights(record, final_claims, index=index, on=on, recent_days=팀설정, current=current)로 확인한다. C가 검증한 claim_id, status="accepted", evidence_ids와 change_uses=[{"evidence_id": ..., "change_id": ...}]가 필요하다. 기간 미설정 시 표시하지 않는다. 검색만 된 근거는 경고하지 않는다.
- D 화면과 TTS는 같은 승인 결과를 사용하고, 확인하지 못한 항목을 구분해 읽는다. 새 문서·세션 종료·턴 변경 시 늦게 도착한 결과와 음성 재생을 함께 폐기한다. 실제 C와 D 구현은 이번 검증에 포함되지 않았다.


## 5. 상태별 후속 처리

|상태·예외|C의 처리|
|---|---|
|record.review / partial_review / check_needed|검토 가능한 절의 집계다. 한 항목만 보류돼도 원래 질문의 다른 항목과 분리한다.|
|절 candidate / review|각각 단서 일치 후보 또는 단서 미사용 후보다. 질문의 대상·주체·시점·부정까지 대조해야 한다.|
|절 check_needed|표현이 다르거나 충돌 가능성이 있다. ids가 비어도 같은 절의 deferred_ids를 확인할 수 있다. 확정할 수 없는 조건은 확인 경로를 찾는다.|
|절 restricted / no_candidates|제한·전송 미승인과 권리·시점·대상 등 허용 범위 내 후보 없음이다. 해당 절을 보내지 않는다. 전체 문서에 답이 없다고 단정하지 않는다.|
|PermissionError|세션·권리·묶음 승인·원본 대응을 재확인한다. 만료된 결과는 폐기하고 화면과 음성 대기도 취소한다.|
|ValueError·파일 오류|입력 형식·버전·지문·응답 대응 문제를 점검한다. 저장소 오류는 시작을 중단하고 정상 세트로 복귀한다.|
|임베딩·통신 오류|기술 오류로 따로 기록한다. 권한을 우회하거나 실패 입력을 자동 재전송하지 않는다.|

## 6. 변경 안내 연결

C의 최종 검증이 끝났을 때만 서버가 확정한 결과로 호출한다. `record`와 승인한 claim별 evidence_ids를 동일한 턴의 원본과 다시 맞춘다. 사용자가 전달한 상태·이벤트 ID를 승인으로 신뢰하지 않는다.

```python
def change_notices(index, record, accepted_claims, on, recent_days, current):
    return b.api.highlights(record, accepted_claims, index=index, on=on,
                            recent_days=recent_days, current=current)
```

change_meta.changes의 상태가 current이고 시행일로부터 경과일이 0 이상 recent_days 미만이어야 한다. 게시일이나 수집일을 기준으로 쓰지 않는다. 변경 안내 자체도 기존 예외와 경과조치를 함께 유지한다. 기간을 정하지 않았거나 사용한 변화가 없으면 빈 목록이다.
