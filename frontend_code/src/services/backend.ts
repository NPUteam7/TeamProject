import type { AnalysisResult, Explanation, QuestionRequest } from '../types/backend'
import type { CameraConnection, RecordedAudio, RecordingConnection, SpeechConnection } from '../types/devices'

// 백엔드와 통신하는 유일한 곳입니다. 서버의 응답을 화면에서 쓰는 형식으로 바꿉니다.
// 서버 주소와 형식은 backend/README.md의 "화면이 부르는 주소"에 있습니다.

/** 개발 서버와 미리보기 서버가 이 주소를 백엔드로 전달합니다. (vite.config.ts) */
const API_URL = '/api'

/** 현재 테스트 데이터를 사용하고 있는지 여부. 개발 서버 주소에 ?scenario=이름 이 있을 때만 사용합니다. */
export const isUsingTestData = import.meta.env.DEV && new URLSearchParams(window.location.search).has('scenario')

/** 백엔드에 연결할 수 없음을 나타내는 오류 */
export class BackendNotConnectedError extends Error {}

/** 답변 대신 어르신께 전할 안내가 있음을 나타내는 오류. message를 그대로 표시하고 읽습니다. */
export class BackendGuideError extends Error {}

/** 테스트 데이터를 쓸 때는 가짜 백엔드를 사용하고, 아니면 연결되지 않았다는 오류를 냅니다. */
async function getTestBackend() {
  if (isUsingTestData) return import('../dev/mockBackend')
  throw new BackendNotConnectedError()
}

/** 서버가 기억하고 있는 현재 문서와 대화의 번호 */
let sessionId: string | null = null

async function request(path: string, options: RequestInit) {
  const response = await fetch(API_URL + path, options)
  // 백엔드는 오류도 JSON으로 보냅니다. JSON이 아니면 백엔드가 꺼져 있는 것입니다.
  if (!response.headers.get('Content-Type')?.includes('application/json')) throw new BackendNotConnectedError()
  // 서버가 다시 켜져 세션이 사라졌으면 다음 촬영 때 새로 만듭니다.
  if (response.status === 404) sessionId = null
  if (!response.ok) throw new Error(`백엔드 오류 ${response.status}`)
  return response.json()
}

/** 서버에 저장된 문서와 대화를 지웁니다. */
export function endSession() {
  if (!sessionId) return
  // keepalive: 창을 닫는 중에도 요청을 끝까지 보냅니다.
  void fetch(`${API_URL}/session/${sessionId}`, { method: 'DELETE', keepalive: true }).catch(() => {})
  sessionId = null
}
window.addEventListener('pagehide', endSession)

// ── 문서와 질문 (항상 백엔드 사용) ─────────────────────

/** 촬영한 사진 전체를 분석해 요약하거나, 재촬영 또는 추가 촬영을 요청합니다. */
export async function analyzeDocument(photos: string[], signal: AbortSignal): Promise<AnalysisResult> {
  if (isUsingTestData) return (await getTestBackend()).analyzeDocument(photos, signal)
  sessionId ??= (await request('/session', { method: 'POST', signal })).session_id as string
  const result = await request(`/session/${sessionId}/photos`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ photos }),
    signal,
  })
  return { status: result.status, photoIndex: result.photo_index, displayText: result.display_text, speechText: result.speech_text }
}

/** 녹음된 질문에 대한 답변을 받습니다. 음성은 백엔드에서 글자로 바꿉니다. */
export async function answerQuestion(question: QuestionRequest, signal: AbortSignal): Promise<Explanation> {
  if (isUsingTestData) return (await getTestBackend()).answerQuestion(question, signal)
  const reply = await request(`/session/${sessionId}/question`, { method: 'POST', body: question.audio, signal })
  // 말씀을 못 들었거나 답을 확인하지 못했으면, 답변 화면으로 가지 않고 다시 말씀해 달라고 안내합니다.
  if (!['success', 'no_evidence'].includes(reply.status)) throw new BackendGuideError(reply.speech_text)
  // 잘못 들었을 때 알 수 있게, 들은 질문을 화면에 함께 표시합니다.
  return { displayText: `질문: ${reply.question}\n\n${reply.display_text}`, speechText: reply.speech_text }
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
