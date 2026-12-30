# RC4 연결 현황 및 실행표

**최종 개발 후보**　[feat/rag-final](https://github.com/NPUteam7/TeamProject/tree/feat/rag-final/b_official)의 RC4다. [RC2](https://github.com/NPUteam7/TeamProject/tree/feat/rag-rc2/b_official) 기준 커밋은 0cdba7c66c641cc1763c21d7165425008b1141c1이다. 팀 서비스 적용 여부와 독립 평가 성능은 미확인이다. Git 사용 시 코드 ZIP 없이 내부 데이터만 추가한다.

## Git 또는 ZIP으로 코드 받기

|위치와 용도|내용|
|---|---|
|B 작업 루트의 `artifacts/Gate3D_B_RC4_FINAL_CODE.zip`|`b_official/handbook/`에 이 세 문서, `b_official/`에 설치 안내와 실행 코드가 있다. 기존 RC2 출처표를 재사용한다|
|`private/official_compact88/Gate3D_C_compact88_RC1_DATA_INTERNAL.zip`|코드와 **같은 상위 폴더**에 풀면 `b_official/data/`가 완성된다. 팀 내부 전용. 이미 같은 해시의 파일이 있다면 재전달 불필요|

- 코드 정책 `b88-4.4-compact-rc4`와 데이터 `b88-portable-4.4-compact-rc1`이 한 쌍이다. 이름의 rc1은 기존 88개 벡터를 그대로 사용한다는 뜻이다. RC4에 맞춰 이름이나 지문을 바꾸지 않는다.
- 데이터 ZIP SHA256은 `adfc0f865605a43c977d29b239fa7f55d712ce56e70b8cfb4d7e3c5bd7a47cd6`이다. 데이터 안의 `manifest.json`은 ID·프로필·파일 해시, `snapshot.json`은 근거·출처·변경과 구조, `cosine.f64`는 정규화된 문서 벡터다. 과거 연구 DB, 원본 파일, 비공개 평가 자료, 재임베딩은 필요 없다.
- `b_official/README.md`가 C 통합 가이드다. `handbook/`에 세 문서가 있고 `example_c41.py`가 진입점이다. `dajeongi_knowledge/official_portable.py`는 저장소와 필터, `official_v41.py`는 배치·선별·반환, `support_cues.py`는 표현과 연결 검토를 맡는다. 파일명과 릴리스 버전은 다르다.

## 첫 실행

전달받은 지문과 두 ZIP의 실제 SHA256을 대조한다. 처음에는 빈 경로를 선택한다. 다음은 Git 대신 두 ZIP을 내려받은 폴더에서 실행하는 PowerShell 예다.

```powershell
Get-FileHash -Algorithm SHA256 -Path .\Gate3D_B_RC4_FINAL_CODE.zip, .\Gate3D_C_compact88_RC1_DATA_INTERNAL.zip
$dst = '.\dajeongi-rc4'
if (Test-Path -LiteralPath $dst) { throw '새 폴더를 지정하세요' }
Expand-Archive -LiteralPath .\Gate3D_B_RC4_FINAL_CODE.zip -DestinationPath $dst
Expand-Archive -LiteralPath .\Gate3D_C_compact88_RC1_DATA_INTERNAL.zip -DestinationPath $dst
Set-Location "$dst\b_official"
uv sync --locked --no-dev --python 3.12.16
uv run --locked --no-dev --no-env-file python check_release.py
uv run --locked --no-dev --no-env-file python verify_data.py
uv run --locked --no-dev --no-env-file python smoke41.py
uv run --locked --no-dev --no-env-file python test_handoff.py
uv run --locked --no-dev --no-env-file python test_rc3.py
uv run --locked --no-dev --no-env-file python test_rc4.py
```

지문 검사, 88개 데이터 확인, 역순 배치 모의 응답, 인계 계약 테스트가 모두 성공해야 한다. 각 명령이 실패하면 중단한다. 코드 검사에 데이터도 필요하다. Git을 사용하는 경우에는 해당 커밋 루트에 데이터 ZIP만 풀고 `b_official`에서 실행한다. 데이터와 환경 파일은 커밋하지 않는다.

## C가 사용할 경로

Python 3.12.16과 uv를 사용한다. 기존 backend의 pyproject.toml, uv.lock, .env, .venv를 유지한다. 우선 B 폴더에서만 설치한다. 같은 프로세스에 통합할 때는 import 경로에 이 버전의 b_official만 넣고 C가 httpx, lxml, pydantic, pymupdf, qdrant-client 버전 호환성을 확인한다. 불일치 시 서버 설정을 덮어쓰지 말고 별도 환경을 유지한다.

```python
from pathlib import Path
import example_c41 as b

def lookup(index, clauses, day, client, current, rights, authorize, authorize_batch):
    record, packet = b.search(
        index, clauses, as_of=day, current=current, rights=rights,
        authorize=authorize, authorize_batch=authorize_batch,
        client=client, batch_size=2, compact=True)
    if packet["version"] != "b88-4.4-compact-rc4":
        raise ValueError("unexpected B release")
    return record, packet

# 워커의 lifespan에 맞춰 한 번 연다.
# with b.api.opened(Path(b.__file__).parent / "data", qdrant=True) as index:
#     ...
```

`clauses` 예시는 `[{"ref":"q1","domain":"driving_license","query":"운전면허 갱신 준비물은 무엇인가요?","focus":["준비물"]}]`이다. 같은 요청의 여러 절에 분야·대상·기한을 남긴다. 서버가 당일 date, 현재 사용자·문서·턴 확인, 자료별 권한, 절과 전송 묶음 승인 및 재시도 없는 인증 클라이언트를 주입한다. 공식용 질의만 전송한다. 권한 검사를 모의 함수로 대체하지 않는다.

`packet.clauses[].ids`는 우선 검토용이다. `deferred_ids`는 같은 절의 `record`에서만 추가 확인한다. `scope_conflict`에 포함된 근거 ID는 해당 절의 답변 생성에 사용하지 않는다. 빈 목록도 모든 적용 조건이 맞는다는 뜻은 아니다. C는 생성 전에 질문과 근거의 적용 대상·시점·조건·예외·행위 주체를 대조한다. `generation_authorized`와 `delivery_authorized`는 false다. 세션 변경 시 폐기한다. 오류를 근거 부족으로 바꾸지 않는다.

## 현재 상태와 다음 확인

- [x] 데이터·코드 대응, 새 폴더에서 기존 환경을 이용한 오프라인 실행, 메모리 Qdrant 재개방, 모의 배치와 반환 계약을 B 환경에서 확인했다. 설치 검사는 외부 요청이 없다. 개발 표본의 질의 임베딩 실측은 별도 기록이다.
- [ ] C PC에서 같은 지문, 실제 서버 인증·세션·시간 제한·허용된 배치 호출과 출처 반환을 확인한다. 기존 인덱스 위에 덮어쓰지 않는다.
- [ ] 촬영물 단독·공식·복합·부분 보류, 사용자 교체, 연도·관할 변경, 오류 시 화면·TTS를 검증한다. 팀원 독립 검색 및 생성 평가, RAG 전후 비교와 전체 E2E는 미완료다.
- [ ] 통합 이후 B 개선은 별도 버전으로 관리한다. 이 브랜치의 `3-file-system/B/`와 `b_official/handbook/` 및 ZIP에 동일한 세 문서를 유지한다. 다른 브랜치와 팀 통합본은 별도로 관리한다.

복귀 시 신규 요청을 멈추고 이전 워커와 진행 중 응답을 종료한다. RC2는 기존 feat/rag-rc2 워커와 동일 88개 데이터 및 원래 정책 지문으로 복귀한다. RC1은 기존 `Gate3D_C_compact88_RC1_CODE.zip`과 같은 88개 데이터, v4.3은 `Gate3D_official_C_v43_INTERNAL.zip`의 74개 세트를 각각 다른 폴더에서 실행한다. `compact=False`는 구버전 복귀 수단이 아니다.
