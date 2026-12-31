# 문서 인식 (A 파트)

안내문 사진에서 개인정보를 가리고 내용을 읽어 JSON으로 만든다.
대상은 운전면허 적성검사, 기초연금, 건강검진 안내문이다.

세 문서 모두 만든 견본 사진으로 실제 서버 모델까지 시험했다. 결과는 `docs/process-log.md` 14번과 15번에 있다. **인쇄해서 찍은 사진으로는 아직 시험하지 않았다.**

## 실행 (Windows, Python 3.12.16)

```powershell
cd document-ocr
uv python install 3.12.16
& (uv python find --system 3.12.16) -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pytest
```

처음 실행할 때 노트북 OCR 모델을 내려받으므로 인터넷 연결이 필요하다. 전체 시험은 2~3분 걸린다.

## 패키지 버전

2026-12-29에 Windows 11, Python 3.12.16에서 시험한 버전이다. 설치 기준은 `requirements.txt`다.

| 패키지 | 사용한 버전 | `requirements.txt` | 용도 |
|---|---|---|---|
| numpy | 2.5.5 | `==2.5.5` | 사진 상태 계산 |
| onnxruntime | 1.32.0 | `==1.32.0` | OCR 모델 실행 |
| rapidocr | 3.10.1 | `==3.10.1` | 글자 인식 |
| pillow | 12.3.0 | `>=11,<13` | 사진 열기와 편집 |
| pydantic | 2.14.4 | `>=2,<3` | JSON 형식 검사 |
| faster-whisper | 1.2.1 | `==1.2.1` | 음성을 글자로 바꾸기 |
| av | 18.1.1 | `==18.1.1` | 음성 파일 열기. 19는 faster-whisper와 맞지 않음 |
| pytest | 9.2.0 | `>=8,<10` | 시험 |

- 버전을 바꿀 때는 팀에 먼저 알리고, 전체 시험을 통과한 뒤 `requirements.txt`와 이 표를 함께 고친다.
- numpy 2.6.0은 Windows Smart App Control에 막혀 쓰지 않는다. 보안 기능은 끄지 않는다.
- Python 3.12.16과 numpy 2.5.5는 B가 쓰는 버전에 맞춘 것이다. C와는 아직 확인하지 않았다.

## 사진 읽기

`.env.example`을 `.env`로 복사하고 `NPU_API_KEY`를 넣는다. `.env`는 저장소에 올라가지 않는다.

```python
from ocr.pipeline import recognize

result = recognize(["앞면.jpg", "뒷면.jpg"], retake_count=0)
if result.document:
    보낼_내용 = result.document.model_dump()   # C의 /document 형식
else:
    print(result.retake_reason, result.can_retry)   # 다시 찍기 안내
```

사진은 문서 종류와 상관없이 항상 앞면, 뒷면 순서로 두 장을 보낸다. 기초연금처럼 한 장짜리 문서면 둘째 사진은 검사하지 않고 버린다.

서버를 쓸 수 없으면 `ocr.vlm_client.ServerError`가 난다. 추측한 결과를 만들지 않는다.
견본으로 채점하려면 `.venv\Scripts\python evaluate.py [license|pension|health_checkup] normal`을 실행한다. 글자가 5도 넘게 기울어진 사진(`tilt`)은 읽지 않고 다시 찍게 한다.

## 음성 질문을 글자로 바꾸기

```python
from stt import load, transcribe

load()                      # 서버를 켤 때 한 번. 처음에는 모델을 내려받는다
질문 = transcribe(audio)    # 브라우저가 녹음한 파일(webm)의 bytes. 말소리가 없으면 ""
```

열 수 없는 파일이면 `ValueError`가 난다. 노트북에서만 처리하고 소리는 저장하지 않는다. **실제 사람 목소리로는 아직 시험하지 않았다.**

## JSON 사용 방법

`examples/`의 파일은 인식 결과 전체다. **C의 `/document`에는 그 안의 `document`만 보낸다.**

| 파일 | 상황 |
|---|---|
| `license.json`, `basic_pension.json`, `health_checkup.json` | 문서별 정상 결과 |
| `partial.json` | 일부를 읽지 못함 |
| `retake.json` | 다시 찍어야 함. `document`는 `null`이므로 보내지 않음 |

- 못 읽은 항목은 `status`가 `unclear`, `text`가 `읽지 못함`이다. 요약이나 답변에 쓰지 않는다.
- 안내문에 원래 비어 있는 칸은 `(빈칸)`이다. 값을 추측하지 않는다.
- 절차는 `data`에 `단계1`, `단계2` 순서로 담는다.
- `applies_to`는 적용 대상이다. 운전면허 항목에는 `전체`, `1종`, `2종` 중 하나가 꼭 들어간다.

예시는 사람이 옮겨 적은 형식 견본이며 인식 결과가 아니다. 운전면허는 2023년, 기초연금과 건강검진은 2026년 자료가 바탕이라 지금과 다를 수 있고,
건강검진의 대상 여부와 비용은 가짜 값이다. 실제 안내에 쓰지 않는다.

## 시연용 견본

`samples/`의 `license`, `pension`, `health_checkup` 폴더에 인쇄용 견본(`print.pdf`)과 시험 사진이 있다. 이름, 주소, 번호는 모두 가짜다.
실제 안내문의 구성을 본떴지만 똑같지는 않다. 정답은 `samples/answers/`에 있으며 채점에만 쓴다.
다시 만들려면 `samples\make_license.py`(운전면허)와 `samples\make_notices.py`(기초연금, 건강검진)를 실행한다. Microsoft Edge가 필요하다.

문제를 어떻게 풀었는지는 [과정 기록](docs/process-log.md)에 있다.
