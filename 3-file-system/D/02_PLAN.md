# 개발 계획 (프론트엔드)

어떻게 만드는지 정한 문서다. 여기 적힌 파일 이름, 함수 이름, 데이터 형식을 코드에서 그대로 쓴다.

## 1. 기술

React 19, TypeScript, Vite 8, Tailwind CSS 4, npm. 라우터와 상태 관리 라이브러리는 쓰지 않는다.

## 2. 폴더와 역할

| 위치 (`frontend_code/src/`) | 역할 |
|---|---|
| `App.tsx` | 화면 연결과 배치 |
| `pages/` | 화면 6개: `HomePage`, `CapturePage`, `LoadingPage`, `SummaryPage`, `QuestionPage`, `AnswerPage` |
| `components/` | 공통 화면 요소: `ButtonBar`, `Header`, `Heading`, `ExplanationText`, `Icon`, `Mascot` |
| `hooks/` | 화면 이동, 웹캠, 음성, 녹음, 타이머, 버튼 입력 |
| `services/backend.ts` | 백엔드 연결 위치 |
| `services/devices.ts` | 설정에 따라 노트북 장치와 백엔드 장치 중 선택 |
| `services/laptop/` | 노트북에 연결한 웹캠, 마이크, 스피커 |
| `config/` | `settings.ts`(장치, 시간, 감도), `buttons.ts`(버튼), `messages.ts`(안내 문구) |
| `types/` | `service.ts`(화면 상태), `backend.ts`(분석과 답변), `devices.ts`(장치) |
| `dev/` | 개발용 테스트 데이터와 미리보기 |
| `ScreenGallery.tsx` | 개발자용 화면 모아보기 |

## 3. 동작 구조

```
웹 버튼 / 키보드 1·2·3 / 아두이노(예정)
        ↓
pressButton(번호)          hooks/useDajeongService.ts
        ↓
장치(services/devices.ts), 백엔드(services/backend.ts)
        ↓
ServiceView (화면 상태)  →  App.tsx  →  pages/
```

화면 상태(`Screen`)는 다음 순서로 바뀐다.

```
home → capture → analyzing → summary → recording → answering → answer
          ↑__________|                     ↑____________________|
       재촬영, 추가 촬영                          추가 질문
```

## 4. 주요 함수

| 함수 | 파일 | 역할 |
|---|---|---|
| `pressButton(buttonNumber)` | `useDajeongService.ts` | 모든 버튼 입력의 공통 시작점 |
| `resetToHome()` | `useDajeongService.ts` | 데이터와 장치를 정리하고 초기 화면으로 이동 |
| `isButtonEnabled(buttonNumber, screen)` | `buttons.ts` | 현재 화면에서 누를 수 있는 버튼인지 확인 |
| `useButtonInput(pressButton)` | `useButtonInput.ts` | 키보드 입력. 아두이노도 여기에 연결 |

## 5. 백엔드와 주고받는 형식

**프론트엔드 안에서 쓰는 형식이며 확정된 API가 아니다.** 실제 API가 다르면 `services/backend.ts`에서 이 형식으로 바꾸고 화면 코드는 고치지 않는다.

| 함수 | 입력 | 반환 |
|---|---|---|
| `analyzeDocument` | `photos: string[]` | `AnalysisResult` |
| `answerQuestion` | `audio: Blob \| string`, `photos: string[]` | `Explanation` |

`Explanation`은 `displayText`(화면용 글)와 `speechText`(음성용 글)로 이루어진다. `AnalysisResult`는 여기에 `status`가 붙는다.

| `status` | 뜻 | 추가 값 |
|---|---|---|
| `complete` | 요약 완료 | 없음 |
| `retake` | 다시 찍기 | `photoIndex`: 다시 찍을 사진 번호, 0부터 시작 |
| `add` | 한 장 더 찍기 | 없음 |

장치를 백엔드에 연결하면 `connectCamera`, `capturePhoto`, `startRecording`, `finishRecording`, `speakText`도 `backend.ts`에서 연결한다. 형식은 `types/devices.ts`에 있다.

## 6. 설정값

`frontend_code/src/config/settings.ts`에서 바꾼다.

| 이름 | 현재 값 | 뜻 |
|---|---|---|
| `CAMERA_LOCATION` | `'laptop'` | 웹캠을 연결한 곳 |
| `MICROPHONE_LOCATION` | `'laptop'` | 마이크를 연결한 곳 |
| `SPEAKER_LOCATION` | `'laptop'` | 스피커를 연결한 곳 |
| `EXCLUDED_CAMERA_NAMES` | 내장 카메라 이름 등 | 사용하지 않을 카메라 |
| `IDLE_TIMEOUT_SECONDS` | 60 | 입력이 없을 때 초기화 |
| `SILENCE_TIMEOUT_SECONDS` | 60 | 녹음 중 말소리가 없을 때 초기화 |
| `PROCESSING_TIMEOUT_SECONDS` | 60 | 분석과 답변을 기다리는 최대 시간 |
| `BUTTON_COOLDOWN_MS` | 500 | 버튼 연속 눌림 방지 |
| `SPEECH_RATE` | 0.85 | 음성 속도 |
| `VOICE_VOLUME_THRESHOLD` | 0.02 | 말소리로 볼 소리 크기 |
| `MIN_VOICE_DURATION_MS` | 300 | 말소리로 볼 최소 길이 |

## 7. 개발 단계

| 단계 | 내용 | 끝났다고 보는 기준 |
|---|---|---|
| 1 | 화면, 상태, 버튼 3개 | 키보드로 전체 흐름이 이어진다 |
| 2 | 노트북 웹캠, 마이크, 스피커 | 실제 장치로 촬영, 녹음, 재생이 된다 |
| 3 | 백엔드 연결 | 실제 문서의 요약과 질문 답변이 나온다 |
| 4 | 아두이노 버튼 연결 | 물리 버튼 3개로 전체 흐름이 이어진다 |
| 5 | 통합 시험 | 시연 기기에서 처음부터 끝까지 동작한다 |

## 8. 코드 규칙

- 파일 하나에 역할 하나를 두고, 가급적 150줄 안으로 쓴다.
- 주요 함수와 상태에는 짧은 한국어 주석을 단다.
- 시간과 문구는 화면 코드에 직접 쓰지 않고 `config/`에 둔다.
- 테스트 데이터는 `dev/`에만 둔다.
- 라이브러리를 추가하거나 버전을 바꿀 때는 팀에 먼저 알린다.
