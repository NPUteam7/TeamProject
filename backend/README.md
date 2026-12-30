# 다정이 실행하기

A(문서 인식, 음성 인식), B(공식 자료 검색), C(요약, 답변)를 서버 하나로 실행하고, D의 화면을 연결한다. Python 3.12.16과 Node.js 22 이상이 필요하다.

## 1. 준비 (처음 한 번)

1. B의 데이터 ZIP(`Gate3D_C_compact88_RC1_DATA_INTERNAL.zip`)을 **저장소 맨 위 폴더**에 푼다. `b_official/data`가 생기면 된다. 이 데이터는 GitHub에 올리지 않는다.
2. `backend/.env.example`을 `backend/.env`로 복사하고 `NPU_API_KEY`를 적는다. DB 항목은 쓰지 않는다.
3. `backend` 폴더에서 설치한다.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt -r ..\document-ocr\requirements.txt "httpx>=0.27,<1" "lxml>=5,<7" "pymupdf>=1.25,<2" "qdrant-client>=1.13,<2"
```

4. `frontend_code` 폴더에서 `npm ci`를 실행한다.

## 2. 실행

창을 두 개 열어 서버와 화면을 각각 켠다.

```powershell
# 서버 (backend 폴더에서)
.venv\Scripts\python -m uvicorn app.main:app --port 8000

# 화면 (frontend_code 폴더에서)
npm run dev -- --host 127.0.0.1
```

서버가 켜지면 안드로이드 휴대폰을 USB로 연결하고(USB 디버깅 허용) 카메라 페이지를 띄운다.

```powershell
# backend 폴더에서. adb가 필요하다(Iriun Webcam을 설치했으면 그 안의 adb를 쓴다)
.venv\Scripts\python connect_phone.py
```

휴대폰 크롬에 "다정이 카메라"가 열리면 카메라를 허용하고 그 화면을 켜 둔다. 촬영하기를 누르면 휴대폰이 사진을 찍어 보내며, 휴대폰에는 남지 않는다. 선을 뺐다 꽂으면 이 명령을 다시 실행한다.

크롬에서 `http://localhost:8443`을 열고 카메라와 마이크를 허용한다. 화면이 `/api`로 보낸 요청은 서버로 전달된다. 키보드 1, 2, 3이 촬영하기, 질문하기, 다시 듣기 버튼이다. 키보드 위에 큰 버튼을 올려 쓸 때는 `QWE/ASD`가 촬영하기, `TYU/GHJ`가 질문하기, `OP[/L;'`가 다시 듣기다.

### 휴대폰 대신 PDF 넣기

촬영 문제인지 그 뒤의 문제인지 나눠 볼 때, 휴대폰을 쓸 수 없을 때 쓴다.

1. 화면에서 촬영하기를 눌러 촬영 화면을 열고, 미리보기 아래의 작은 "PDF 넣기" 버튼으로 PDF나 사진(JPG, PNG)을 고른다. 견본은 `document-ocr/samples`의 분야별 폴더에 있는 `print.pdf`다.
2. 카메라 자리에 파일이 보이면 평소처럼 촬영하기를 두 번 누른다. 첫 쪽이 앞면, 둘째 쪽이 뒷면으로 들어간다. 한 쪽짜리는 뒷면에 빈 종이를 넣고, 셋째 쪽부터는 쓰지 않는다.
3. 다시 휴대폰으로 찍으려면 촬영 화면에서 "휴대폰으로 찍기"를 누른다. 서버를 다시 켜도 휴대폰으로 돌아간다.

버튼을 숨기려면 `frontend_code/src/config/settings.ts`의 `SHOW_FILE_BUTTON`을 `false`로 바꾼다.

파일은 서버 메모리에만 두며, 사진과 똑같이 개인정보를 가린 뒤에 읽는다.

### 알아 두기

- 메모리가 8GB인 노트북에서는 다른 프로그램을 닫는다. 메모리가 모자라면 사진에서 이름을 가리는 시간이 20초에서 50초 넘게 늘어난다. 단계별 시간은 서버 창의 `Photos:` 줄에 나온다.
- 서버를 처음 켤 때는 음성 모델을 내려받느라 30초쯤 더 걸린다.
- 서버 없이 화면만 보려면 `http://localhost:8443/?scenario=normal`을 연다. 가짜 데이터를 쓴다.
- 휴대폰 대신 노트북에 연결한 웹캠을 쓰려면 `frontend_code/src/config/settings.ts`의 `CAMERA_LOCATION`을 `'laptop'`으로 바꾼다. 카메라가 두 대면 `EXCLUDED_CAMERA_NAMES`에 쓰지 않을 카메라 이름을 적는다.

## 3. 화면이 부르는 주소

| 순서 | 주소 | 보내는 것 | 받는 것 |
|---|---|---|---|
| 1 | `POST /session` | 없음 | `session_id` |
| 2 | `POST /session/{id}/photos` | `{"photos": [data URL, ...]}` 지금까지 찍은 사진 전부 | `status`: `add`(뒷면도 찍기), `retake`(다시 찍기), `complete`(요약 완료) |
| 3 | `POST /session/{id}/question` | 녹음 파일 그대로 (`audio/webm`) | 들은 질문, 화면용 글, 음성용 글, 출처 |
| 4 | `DELETE /session/{id}` | 없음 | 저장된 문서와 대화 삭제. 처음 화면으로 돌아가거나 창을 닫으면 부른다 |

## 4. 시험

```powershell
.venv\Scripts\python -m pytest tests
.venv\Scripts\python evaluate_answers.py pension evaluation\pension-result.md
.venv\Scripts\python evaluate_answers.py license evaluation\license-result.md
.venv\Scripts\python evaluate_answers.py health_checkup evaluation\health_checkup-result.md
```

첫 번째는 모델 없이 돌아간다. 나머지는 분야마다 실제 모델에 질문 20개를 묻고 채점한다. 검색이나 답변을 고치면 세 분야를 모두 다시 돌려 결과를 비교한다.
