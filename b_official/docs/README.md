# 다정이 · B 공식 지식 검색 모듈 RC4

다정이는 어르신이 안내문을 읽고 다음에 무엇을 해야 할지 이해하도록 돕는 문서 안내 서비스입니다. B는 추가 질문에 공식 기준이 필요할 때 **질문별 근거, 출처, 적용 조건**을 찾아 반환합니다.

예를 들어 면허 갱신을 앞둔 분이 준비물과 비용을 함께 묻는다면, 두 질문에 같은 면허 종류와 신청 방식을 유지합니다. 서류 안내를 찾았더라도 그 자료가 비용까지 뒷받침하는지는 따로 확인합니다. 개인 기한은 촬영 문서와 대조하고, 최종 답변 생성과 검증은 호출 측에서 담당합니다.

**B 최종 개발 버전**은 RC4(`b88-4.4-compact-rc4`)입니다. 2026-12-30 기준으로 팀 서비스 연동은 진행 중입니다. 이 안내서는 B 모듈의 검색과 근거 반환까지 다룹니다.

[설치와 확인](#설치와-확인) · [호출 예시](#호출-예시) · [출처 관리표](SOURCES.md) · [개발 과정과 기술 선택](#개발-과정과-기술-선택) · [파일 안내](#파일-안내)

> 이 문서는 [RC4 공유 커밋](https://github.com/NPUteam7/TeamProject/commit/5568929710914d29870912a4c55321f72edd792c)의 후속 안내입니다. [배포 당시 README](../README.md)와 [인계 기록](../handbook/)은 당시 진행 상태를 담고 있으며 파일 지문 검사를 위해 그대로 보존했습니다.

## 공식 지식은 어떻게 만들었나

| 지원 분야 | 검색 근거 | 주요 출처 | 확인할 수 있는 내용 |
|---|---:|---|---|
| 운전면허 | 30 | 한국도로교통공단, 국가법령정보센터, 국민권익위원회 | 면허 갱신과 적성검사, 교육, 서류·비용, 경과조치 |
| 기초연금 | 35 | 보건복지부, 국민연금공단, 국가법령정보센터 | 신청·대리, 가구 기준, 소득인정액, 결정과 지급 절차 |
| 건강검진 | 23 | 보건복지부, 질병관리청, 국가암정보센터, 지역 보건기관 | 대상·검사 항목·주기, 방문 준비와 지역별 안내 |

**고유 제목 24개 → 관리 행 27개 → 검색 청크 88개**

같은 제목도 형식이나 조항이 다르면 관리 행을 나눕니다. 검색 청크는 질문에 필요한 조건과 예외를 함께 읽을 수 있게 만든 단위입니다. [원문별 역할과 URL](SOURCES.md)에서 발췌 60개와 재구성 28개의 구성을 확인할 수 있습니다. 예를 들어 [한국도로교통공단의 갱신 안내](https://www.safedriving.or.kr/diGuide/selectDiGuide01.do?menuCd=MN-PO-1211)는 방문 절차에, [도로교통법 개정문](https://www.law.go.kr/lsRvsDocListP.do?lsId=001638)은 변경 전후의 적용 조건에 쓰입니다.

- **HTML과 법령**은 메뉴를 제거하고 제목·목록·질문과 답을 묶었습니다. 면허 갱신기간처럼 전환 시점이 중요한 근거는 본문과 개정 부칙을 연결했습니다.
- **PDF**는 페이지를 추적하고 표의 행·열과 단위·각주를 대조했습니다. 기초연금 표는 연도와 가구 유형, 산식은 변수 정의와 적용 조건을 함께 보존했습니다.
- **HWPX와 검진 별표 PDF**는 각각 XML 표 구조와 원표의 병합 셀을 따라 검사명과 대상·주기를 연결했습니다. 지역 한정 자료는 전국 제도와 구분했습니다.

## 검색 흐름

```mermaid
flowchart TD
  A["공식 원문과 판본 확인"] --> B["구조별 청킹과 출처 연결"]
  B --> C["문서 임베딩 사전 생성"]
  C --> D["88개 근거와 벡터 묶음"]
  D --> E["시작 시 지문 대조 후 Qdrant Local Mode에 적재"]
  F["비식별 질문 절과 조회 조건"] --> G["요청 유효성·자료 범위·전송 권한 확인"]
  G --> H["허용한 질의만 임베딩"]
  E --> I["허용 범위 내 코사인 검색"]
  H --> I
  I --> J["관련 조항 보충과 절차·대상 대조"]
  J --> K["record · 전체 반환 후보"]
  J --> L["packet · 우선 근거와 검토할 ID"]
```

학교 **Furiosa RNGD NPU API**의 `furiosa-ai/Qwen3-Embedding-8B`를 사용합니다. 문서와 질문을 같은 4,096차원 공간에 놓고 코사인 유사도로 비교합니다. 문서 벡터는 미리 만들어 재사용합니다. Qdrant는 워커별 메모리에서 열리므로 별도 DB 서버나 원본 PDF가 필요하지 않습니다.

1. **검색 전** 분야·기준일·지역·자료 이용 권한을 확인합니다. 일반 검토 후보 83개, 해당 지역 4개, 이력 전용 1개 중 실제 허용 집합은 요청마다 달라집니다.
2. **후보 확보** · `compact=True`에서는 절별로 내부 상위 10개까지 검토합니다. `rank`에는 앞 3개까지 기록하고 관련 조항과 후순위 후보를 선택적으로 보충합니다.
3. **우선 선별** · 유사도 차이와 표현 단서를 참고하면서 신청과 지급, 행위 주체, 대상과 시점을 대조합니다. 필요하면 허용된 같은 분야의 제목과 본문에서 근거를 복원합니다. 내부 순위, 반환 후보, 실제 인용은 서로 다른 단계입니다.

## 설치와 확인

**GitHub 코드만으로는 88개 근거 검색을 실행할 수 없습니다.** 팀 내부 데이터 ZIP을 별도로 받아야 합니다. RC4의 검색 정책은 `b88-4.4-compact-rc4`, 데이터는 RC2와 같은 `b88-portable-4.4-compact-rc1`입니다. 파일명의 RC1은 정상입니다.

- Python **3.12.16**, uv, [pyproject.toml](../pyproject.toml)과 [uv.lock](../uv.lock)을 사용합니다. 잠금 환경의 주요 패키지는 `qdrant-client 1.21.0`, `httpx 0.29.0`, `pydantic 2.14.4`, `lxml 6.2.1`, `pymupdf 1.28.2`입니다.
- 아래 PowerShell 예시는 기존 통합 폴더와 분리한 새 복제본에서 실행합니다. ZIP은 복제본의 상위 폴더에 둡니다. 패키지나 Python이 로컬에 없으면 설치 시 다운로드가 필요합니다.

```powershell
git clone --single-branch --branch feat/rag-final https://github.com/NPUteam7/TeamProject.git dajeongi-rc4
if ($LASTEXITCODE -ne 0) { throw '복제 실패' }
$zip = '.\Gate3D_C_compact88_RC1_DATA_INTERNAL.zip'
$expected = 'adfc0f865605a43c977d29b239fa7f55d712ce56e70b8cfb4d7e3c5bd7a47cd6'
if ((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -ne $expected) { throw '데이터 지문 불일치' }
Expand-Archive -LiteralPath $zip -DestinationPath .\dajeongi-rc4 -ErrorAction Stop
Set-Location .\dajeongi-rc4\b_official -ErrorAction Stop
uv sync --locked --no-dev --python 3.12.16
if ($LASTEXITCODE -ne 0) { throw '설치 실패' }
foreach ($script in 'check_release.py','verify_data.py','smoke41.py') {
    uv run --locked --no-dev --no-env-file python $script
    if ($LASTEXITCODE -ne 0) { throw "$script 실패" }
}
```

정상이라면 순서대로 **52개 파일 지문 일치**, **88개 근거 확인**, **모의 요청 2건의 응답 순서 복원**이 표시됩니다. 52개에는 내부 데이터 3개가 포함됩니다. `smoke41.py`는 네트워크를 사용하지 않습니다. 회귀 확인이 필요하면 같은 방식으로 `test_handoff.py`, `test_rc3.py`, `test_rc4.py`를 실행합니다.

## 호출 예시

[example_c41.search()](../example_c41.py)는 동기 함수입니다. `b_official/`을 모듈 경로로 사용하고, 앱 시작 시 인덱스를 한 번 열어 워커 수명 동안 재사용합니다. 아래 함수는 호출 측이 인증된 클라이언트와 권한 판정 함수를 제공할 때 사용합니다. `lookup()` 호출 시 승인된 질의가 있으면 실제 API 요청이 발생합니다.

```python
from pathlib import Path
import example_c41 as b

def open_index():
    # 앱 시작 시 with open_index() as index: 로 열고 종료 시 닫습니다.
    return b.api.opened(Path(b.__file__).parent / "data", qdrant=True)


def lookup(index, client, on, current, rights, authorize, authorize_batch):
    clauses = [
        dict(ref="bring", domain="driving_license",
             query="2종 면허를 방문 갱신할 때 준비물은 무엇인가요?", focus=["준비물"]),
        dict(ref="fee", domain="driving_license",
             query="2종 면허를 방문 갱신할 때 수수료는 얼마인가요?", focus=["수수료"]),
    ]
    record, packet = b.search(
        index, clauses, as_of=on, current=current, rights=rights,
        authorize=authorize, authorize_batch=authorize_batch,
        client=client, batch_size=2, compact=True,
    )
    if packet["version"] != "b88-4.4-compact-rc4":
        raise ValueError("검색 정책 불일치")
    return clauses, record, packet
```

- `domain`은 `driving_license`, `basic_pension`, `health_screening` 중 하나입니다. 절마다 고유한 `ref`를 부여하고 확인된 공통 문맥을 유지합니다. 선택 항목 `focus`에는 해당 질의에 실제로 들어 있는 표현만 넣습니다. `as_of`는 조회 기준일인 `datetime.date`, `requested_year`는 절에서 묻는 연도입니다.
- `current()`는 요청의 유효성, `rights(id)`는 자료별 사용 권한, `authorize(row)`와 `authorize_batch(batch)`는 각각 절과 전송 묶음의 허용 여부를 확인합니다. 모의 예시의 무조건 허용 설정을 실제 요청에 쓰지 않습니다.
- 실제 호출은 학교 `https://endpoint.access.furiosa.dev/v1`에 연결된 `httpx.Client`로 `POST /embeddings`를 사용합니다. 기본 배치는 1개, 최대 2개입니다. 같은 요청 안에서 승인된 동일 질의의 벡터를 재사용합니다. 촬영 원문과 개인정보를 전송하지 않으며 인증정보는 코드에 두지 않습니다. HTTPS 인증서 검증을 유지하고 리디렉션과 자동 재시도를 끕니다.

| 반환 항목 | 사용하는 방법 |
|---|---|
| `record` | 절별 순위와 연결 근거, 반환 후보 및 점수를 보관합니다. 내부 상위 10개 전체와 일치하지 않을 수 있습니다. |
| `packet` | `clauses[].ids`를 `evidence[].evidence_id`에 연결합니다. 우선 검토할 근거만 포함합니다. |
| `deferred_ids` | 필요한 조건이 빠졌다면 같은 요청·절의 원본으로 `deferred_review()`를 호출해 한 건씩 검토합니다. 일괄 추가하지 않습니다. |
| `scope_conflict` | 해당 절에서 사용하지 않을 ID입니다. 빈 배열도 모든 적용 조건의 충족을 보장하지 않습니다. |
| `change_meta` | 최종적으로 인용한 변경점만 확인합니다. 게시일 대신 시행일과 경과조치를 보고, 최근 기간은 호출 측에서 설정합니다. |

`check_needed`는 추가 확인, `restricted`는 요청 제한, `no_candidates`는 허용 범위 안의 후보 부재입니다. 통신 장애는 별도 오류로 처리합니다. 검색 결과의 `generation_authorized`와 `delivery_authorized`는 모두 `False`입니다. [입력 예시](../request.example.json) · [반환 구조 예시](../response.example.json)

## 개발 과정과 기술 선택

| 단계 | 주요 설계 결정 |
|---|---|
| Gate 0~2 | 모델 응답의 차원과 순서를 확인하고 표의 머리글과 주석을 구조 단위로 복원했습니다. 촬영 장문 검색도 별도 시험했습니다. |
| Gate 3~공식 v3 | 첫 개발 색인 36개를 44개, 48개로 확장하고 공식 지식 v3에서 66개를 비교했습니다. 문서 벡터를 재사용하면서 검색 누락과 생성 입력 누락을 구분했습니다. |
| v4~v4.3 | 코사인 전수 비교와 Qdrant 순위를 대조한 후 이식 가능한 데이터 묶음으로 정리했습니다. 검진 별표 등을 보강해 74개로 늘리고 후보와 우선 목록을 분리했습니다. |
| v4.4 RC1~RC2 | 생활 질문에 필요한 자료를 더해 88개로 구성했습니다. 일상어와 행정용어의 차이를 줄이기 위해 보조 어휘와 연결 조항을 활용했습니다. |
| RC3~RC4 | 후순위의 관련 조항까지 검토하도록 후보 범위를 넓혔습니다. 우선 목록을 구성할 때는 절차·행위 주체·대상을 대조하고, 서비스 범위 밖으로 판단한 절은 우선 근거를 비워 둡니다. |

**검색 단위** · 고정 길이 분할과 구조 기반 청킹을 비교했습니다. 표의 값과 단위, 법령 본문과 예외를 함께 읽을 수 있도록 문서 구조를 기준으로 청크를 만들었습니다.

**후보 검색과 선별** · Dense, BM25, Hybrid 검색을 비교한 뒤 Dense 검색과 조건별 선별을 채택했습니다. 질문과 원문의 표현이 달라도 벡터로 후보를 찾고, 같은 행정용어가 서로 다른 절차에 쓰일 때는 제목·본문과 적용 조건을 대조합니다.

**추가 모델 호출** · 재정렬 모델과 LLM 기반 질의 재작성도 시험했습니다. 재정렬은 이미 찾은 후보 안에서만 순서를 바꿀 수 있고, 재작성 과정에서 질문의 대상이나 조건이 달라질 수 있습니다. RC4는 원래 질문 절을 유지하고 관련 조항을 선택적으로 보충합니다. 검색 시 별도 생성 모델이나 재정렬 모델을 호출하지 않습니다.

**연동 시 주의점** · 지역·시점·예외가 복합적으로 얽힌 경우에는 같은 질문 절의 근거와 출처를 다시 대조합니다. 일반 제도에 대한 설명과 개인별 자격·지급액의 확정은 구분해야 합니다.

## 파일 안내

| 위치 | 역할 |
|---|---|
| [example_c41.py](../example_c41.py) · [smoke41.py](../smoke41.py) | 호출 진입점과 오프라인 연결 예시 |
| [official_portable.py](../dajeongi_knowledge/official_portable.py) · [embedding.py](../dajeongi_knowledge/embedding.py) | 데이터 검증, Qdrant 적재와 검색, 임베딩 통신 |
| [official_v41.py](../dajeongi_knowledge/official_v41.py) · [relevance.py](../dajeongi_knowledge/relevance.py) · [specificity.py](../dajeongi_knowledge/specificity.py) | 배치와 우선 근거 구성, 불일치 점검과 보충. 파일명은 이전 버전부터 유지합니다. |
| [release.json](../release.json) · [check_release.py](../check_release.py) · [verify_data.py](../verify_data.py) | 정책·데이터 버전과 파일 지문 대조 |
| `data/` · 팀 내부 전용 | `manifest.json`은 프로필·ID 순서·지문, `snapshot.json`은 본문·출처·조건, `cosine.f64`는 정규화한 88개 벡터입니다. |
| [3-file system](../../3-file-system/B/) · [handbook](../handbook/) | 배포 당시의 [계획과 역할](../../3-file-system/B/task_plan.md), [설계 근거](../../3-file-system/B/findings.md), [진행과 복귀 절차](../../3-file-system/B/progress.md)를 두 위치에 보존합니다. |

**통합과 복귀** · 기존 서버의 `pyproject.toml`, `uv.lock`, 환경 설정을 덮어쓰지 않습니다. RC2로 돌아갈 때는 진행 중인 요청을 정리하고 [RC2 코드](https://github.com/NPUteam7/TeamProject/tree/feat/rag-rc2/b_official)와 같은 88개 데이터를 별도 워커에서 다시 엽니다. `compact=False`는 RC2 복귀 스위치가 아닙니다. [v4.3](https://github.com/NPUteam7/TeamProject/tree/feat/rag/b_official)은 전용 74개 데이터와 함께 사용합니다.
