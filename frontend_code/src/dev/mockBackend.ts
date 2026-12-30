import type { AnalysisResult, Explanation, QuestionRequest } from '../types/backend'
import type { CameraConnection, RecordingConnection, SpeechConnection } from '../types/devices'
import { createTestCameraFrame, testAddGuide, testAnswer, testLongSummary, testRetakeGuide, testSummary } from './testData'

// 개발 서버에서만 사용하는 가짜 백엔드입니다. 사진과 음성을 실제로 분석하지 않습니다.
// 주소 뒤에 ?scenario=이름 을 붙이면 실제 백엔드 대신 사용합니다.
// normal: 바로 요약,
// retake: 재촬영, add: 추가 촬영, long: 긴 요약, error: 분석 실패,
// answer-error: 답변 실패, timeout: 응답 없음,
// camera-error: 웹캠 연결 실패, camera-disconnect: 5초 뒤 웹캠 끊김, capture-error: 촬영 실패

const RESPONSE_DELAY_MS = 2000

/** 재촬영을 이미 한 번 요청했는지 기억합니다. */
let hasRequestedRetake = false

const getScenario = () => new URLSearchParams(window.location.search).get('scenario')

/** 실제 서버처럼 잠시 기다립니다. 요청이 취소되면 바로 끝냅니다. */
async function wait(signal: AbortSignal, delay = RESPONSE_DELAY_MS) {
  signal.throwIfAborted()
  return new Promise<void>((resolve, reject) => {
    const timer = window.setTimeout(resolve, delay)
    signal.addEventListener('abort', () => { window.clearTimeout(timer); reject(signal.reason) }, { once: true })
  })
}

/** 실제 웹캠 대신 1초마다 바뀌는 예시 문서 그림을 보냅니다. */
export async function connectCamera({ onFrame, onDisconnect, signal }: CameraConnection) {
  await wait(signal, 500)
  if (getScenario() === 'camera-error') throw new Error('테스트용 웹캠 오류')
  let seconds = 0
  onFrame(createTestCameraFrame(seconds))
  const timer = window.setInterval(() => {
    seconds++
    onFrame(createTestCameraFrame(seconds))
    if (getScenario() === 'camera-disconnect' && seconds === 5) onDisconnect()
  }, 1000)
  signal.addEventListener('abort', () => window.clearInterval(timer), { once: true })
}

export async function capturePhoto(signal: AbortSignal) {
  await wait(signal, 300)
  if (getScenario() === 'capture-error') throw new Error('테스트용 촬영 오류')
  return `test-photo-${Date.now()}`
}

/** 실제 마이크 대신 1초마다 말소리가 들린 것으로 처리합니다. */
export async function startRecording({ onVoice, signal }: RecordingConnection) {
  await wait(signal, 300)
  const timer = window.setInterval(onVoice, 1000)
  signal.addEventListener('abort', () => window.clearInterval(timer), { once: true })
}

export async function finishRecording(signal: AbortSignal) {
  await wait(signal, 300)
  return 'test-recording'
}

/** 소리는 나지 않고, 글 길이에 맞춰 읽는 시간만 흉내 냅니다. */
export async function speakText(text: string, { onProgress, signal }: SpeechConnection) {
  const steps = 10
  for (let step = 1; step <= steps; step++) {
    await wait(signal, text.length * 150 / steps)
    onProgress(step / steps)
  }
}

export async function analyzeDocument(photos: string[], signal: AbortSignal): Promise<AnalysisResult> {
  const scenario = getScenario()
  await wait(signal, scenario === 'timeout' ? 24 * 60 * 60 * 1000 : undefined)

  if (scenario === 'error') throw new Error('테스트용 분석 오류')
  if (scenario === 'add' && photos.length === 1) return { status: 'add', ...testAddGuide }
  if (scenario === 'retake') {
    hasRequestedRetake = !hasRequestedRetake
    if (hasRequestedRetake) return { status: 'retake', photoIndex: photos.length - 1, ...testRetakeGuide }
  }
  return { status: 'complete', ...(scenario === 'long' ? testLongSummary : testSummary) }
}

export async function answerQuestion(_request: QuestionRequest, signal: AbortSignal): Promise<Explanation> {
  await wait(signal)
  if (getScenario() === 'answer-error') throw new Error('테스트용 답변 오류')
  return testAnswer
}
