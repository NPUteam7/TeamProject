# 5. NPU 추론

[문서 목록](README.md) · 이전: [4. 해결 방안 설계](4-design.md) · 다음: [6. RAG 답변 품질](6-rag-quality.md)

문서를 읽고, 요약하고, 답하고, 답을 확인하는 **모든 생성형 AI 추론을 Furiosa RNGD에서** 한다. 노트북에서는 개인정보 때문에 밖으로 보낼 수 없는 일(이름 가리기, 음성 인식)만 한다.

## 어떤 모델을 어디에 쓰나

| 모델 (RNGD) | 하는 일 | 부르는 코드 |
|---|---|---|
| `Qwen3-VL-32B-Instruct` | 가린 사진에서 글과 표 읽기 | [vlm_client.py](../document-ocr/ocr/vlm_client.py) |
| `EXAONE-4.5-33B-FP8` | 같은 사진을 따로 읽어 교차 확인 | [reader.py](../document-ocr/ocr/reader.py) |
| `EXAONE-4.5-33B-FP8` | 요약, 답변, 문장별 근거 비교 | [npu.py](../backend/app/services/npu.py), [grounding.py](../backend/app/services/grounding.py) |
| `Qwen3-Embedding-8B` | 질문을 4,096차원 벡터로 바꿔 공식 자료 검색 | [rag.py](../backend/app/services/rag.py) |

접속 주소는 `https://endpoint.access.furiosa.dev/v1`이고 OpenAI 호환 형식으로 부른다. 운전면허 안내문 한 건을 읽는 데 NPU 요청이 **약 19번** 간다. 두 모델이 구역과 표를 나눠 읽기 때문이다.

## 실행 기록

2026-12-31 08:04에 세 모델을 직접 불러 남긴 기록이다.

```text
[2026-12-31 08:04:22] endpoint = https://endpoint.access.furiosa.dev/v1

GET  /models                                             0.32초
     furiosa-ai/EXAONE-4.5-33B-FP8, furiosa-ai/Qwen3-VL-32B-Instruct,
     furiosa-ai/Qwen3-Embedding-8B 외 4개

POST /chat/completions  furiosa-ai/EXAONE-4.5-33B-FP8     0.82초
     입력 68토큰, 출력 38토큰, finish_reason = stop
     "적성검사 수수료는 일반 면허증은 16,000원, 모바일IC 면허증은
      21,000원이며, 신체검사비는 별도로 발생합니다."

POST /chat/completions  furiosa-ai/Qwen3-VL-32B-Instruct  5.69초
     입력 5,759토큰(기초연금 견본 사진 포함), 출력 84토큰, finish_reason = stop
     "2026년 기초연금 안내문 / 신청 대상 [65세 이상] ..."

POST /embeddings        furiosa-ai/Qwen3-Embedding-8B     0.27초
     입력 13토큰, 4,096차원
```

이어서 08:05에 **화면에서 음성 답변까지** 한 번에 실행했다(운전면허 견본 PDF, 컴퓨터가 만든 목소리).

| 단계 | 시간 | 화면 |
|---|---:|---|
| 촬영하기를 누른 뒤 요약까지 | 116.3초 | [요약](images/05-summary.png), [지금 금액](images/05b-summary-bottom.png) |
| 질문을 마친 뒤 답변까지 | 14.1초 | [답변과 출처](images/07-answer.png) |

## NPU에서 실제로 부딪힌 문제

가짜 서버로 한 시험에서는 나오지 않고 **실제 모델을 불러야만 알 수 있던 문제**들이다.

| 문제 | 원인 | 해결 | 결과 |
|---|---|---|---|
| 요약이 비어서 온다 | EXAONE이 "생각하기"에 글자 수 한도를 다 썼다 | `enable_thinking: False` | 68.6초 뒤 실패 → 12~15초에 성공 |
| 답의 JSON이 깨진다 | 마지막 `}`를 빠뜨리거나 하나 더 붙였다 | `response_format`으로 형식을 강제 | JSON 오류로 멈추던 문제 해결 |
| 형식을 강제하자 구역 이름이 한 칸씩 밀린다 | 서버가 키를 알파벳순으로 만들어 내용을 이름보다 먼저 썼다 | 키 이름을 `lines`에서 `texts`로 바꿔 순서를 맞춤 | 이름과 내용이 맞음 |
| 한 구역을 읽는 데 120초가 넘는다 | 답에 넣을 구역 수의 상한이 없었다 | 스키마에 상한을 둠 | 같은 종류의 요청이 5초 |
| 가끔 60초 동안 답이 없다 | 원인을 알 수 없음. 같은 요청 94개를 다시 보내니 모두 24초 안에 끝남 | 30초가 지나면 같은 요청을 하나 더 보내고 먼저 온 답을 씀 | 요청 하나가 멈춰도 실패하지 않음 |
| 두 모델이 똑같이 틀린다 | 우리가 질문에 넣은 예시를 둘 다 베꼈다 | 예시를 뺌 | 대상이 틀린 채 확정 2건 → 0건 |

자세한 과정: [두 모델로 읽고 비교하기](journey/02-two-models.md), [왜 이렇게 오래 걸릴까](journey/07-speed.md)

## 모델마다 쓰임이 다른 이유

| 고민 | 판단 |
|---|---|
| 한 모델로 모두 할 수 없을까 | 읽은 값이 맞는지 확인하려면 **서로 다른 모델**이 필요하다 |
| 어느 쪽을 읽기의 기준으로 할까 | 견본에서 EXAONE은 뒷면의 작은 글씨를 자주 틀렸다(2022년을 2021년으로, 지역번호 053을 058로). Qwen3-VL이 더 정확해 기준으로 삼고 EXAONE은 확인에 쓴다 |
| Reranker도 쓸 수 있는데 | 첫 순위는 일부 좋아졌지만 빠진 자료를 되살리지 못하고 느려져 쓰지 않는다 ([기록](journey/04-rag-and-storage.md#4-5-어떤-검색-방식을-쓸까-b-파트)) |

## 직접 확인하는 방법

`backend/.env`에 키를 넣은 뒤 실행한다. 설치는 [실행 안내](../backend/README.md)에 있다.

```powershell
cd backend
.venv\Scripts\python test_models.py                                          # 연결과 모델 목록
.venv\Scripts\python evaluate_answers.py pension evaluation\pension-result.md  # 질문 20개를 실제 모델로 채점

cd ..\document-ocr
..\backend\.venv\Scripts\python evaluate.py pension normal                    # 견본 사진을 실제 모델로 읽고 채점
```

## 한계

- 위 시간은 한두 번 잰 값이다. 같은 문서도 실행할 때마다 달랐다.
- 문서 두 개를 동시에 보내면 운전면허 요약이 76.5초에서 118.8초로 늘었다. 여러 명이 함께 쓰는 상황은 시험 전이다.
- 처리량이나 전력을 GPU와 비교하지 않았다.
