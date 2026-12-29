import type { AnalysisResult, Explanation, QuestionRequest } from '../types/backend'
import type { CameraConnection, RecordedAudio, RecordingConnection, SpeechConnection } from '../types/devices'

// 백엔드를 연결할 위치입니다. API가 확정되면 아래 함수의 내용을 실제 요청으로 바꿔 주세요.

/** 현재 테스트 데이터를 사용하고 있는지 여부 */
export const isUsingTestData = import.meta.env.DEV

/** 백엔드가 아직 연결되지 않았음을 나타내는 오류 */
export class BackendNotConnectedError extends Error {}

/** 개발 서버에서는 가짜 백엔드를 사용하고, 배포용 빌드에서는 연결되지 않았다는 오류를 냅니다. */
async function getTestBackend() {
  if (import.meta.env.DEV) return import('../dev/mockBackend')
  throw new BackendNotConnectedError()
}

// ── 문서와 질문 (항상 백엔드 사용) ─────────────────────

/** 촬영한 사진 전체를 분석해 요약하거나, 재촬영 또는 추가 촬영을 요청합니다. */
export async function analyzeDocument(photos: string[], signal: AbortSignal): Promise<AnalysisResult> {
  // TODO: 실제 문서 분석 요청
  return (await getTestBackend()).analyzeDocument(photos, signal)
}

/** 녹음된 질문에 대한 답변을 받습니다. STT 처리 위치는 아직 정해지지 않았습니다. */
export async function answerQuestion(request: QuestionRequest, signal: AbortSignal): Promise<Explanation> {
  // TODO: 실제 질문 요청
  return (await getTestBackend()).answerQuestion(request, signal)
}

// ── 백엔드에 연결한 장치 (설정이 'backend'일 때만 사용) ──────

export async function connectCamera(connection: CameraConnection): Promise<void> {
  // TODO: 웹캠 영상을 받아 connection.onFrame으로 전달
  return (await getTestBackend()).connectCamera(connection)
}

export async function capturePhoto(signal: AbortSignal): Promise<string> {
  // TODO: 실제 촬영 요청
  return (await getTestBackend()).capturePhoto(signal)
}

export async function startRecording(connection: RecordingConnection): Promise<void> {
  // TODO: 녹음 시작 요청. 말소리가 들리면 connection.onVoice 실행
  return (await getTestBackend()).startRecording(connection)
}

export async function finishRecording(signal: AbortSignal): Promise<RecordedAudio> {
  // TODO: 녹음 종료 요청
  return (await getTestBackend()).finishRecording(signal)
}

export async function speakText(text: string, connection: SpeechConnection): Promise<void> {
  // TODO: 음성 재생 요청. 재생이 끝나면 완료
  return (await getTestBackend()).speakText(text, connection)
}
