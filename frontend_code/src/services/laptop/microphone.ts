import type { RecordingConnection } from '../../types/devices'
import { startVoiceDetection } from './voiceDetector'

/** 진행 중인 녹음과 지금까지 저장된 음성 조각 */
let currentRecording: { mediaRecorder: MediaRecorder; audioChunks: Blob[] } | null = null

/** 노트북 마이크로 녹음을 시작합니다. */
export async function startRecording({ onVoice, signal }: RecordingConnection) {
  const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
  const turnOffMicrophone = () => stream.getTracks().forEach(track => track.stop())
  if (signal.aborted) turnOffMicrophone()
  signal.throwIfAborted()
  signal.addEventListener('abort', turnOffMicrophone, { once: true })

  const mediaRecorder = new MediaRecorder(stream)
  const recording = { mediaRecorder, audioChunks: [] as Blob[] }
  mediaRecorder.ondataavailable = event => recording.audioChunks.push(event.data)
  mediaRecorder.start()
  currentRecording = recording

  const stopVoiceDetection = startVoiceDetection(stream, onVoice)
  signal.addEventListener('abort', () => {
    stopVoiceDetection()
    if (currentRecording === recording) currentRecording = null
  }, { once: true })
}

/** 녹음을 끝내고 음성 파일을 반환합니다. */
export async function finishRecording() {
  if (!currentRecording) throw new Error('진행 중인 녹음이 없습니다.')
  const { mediaRecorder, audioChunks } = currentRecording
  // 마지막 음성 조각까지 저장된 뒤에 파일을 만듭니다.
  if (mediaRecorder.state !== 'inactive') {
    await new Promise<void>(resolve => {
      mediaRecorder.onstop = () => resolve()
      mediaRecorder.stop()
    })
  }
  return new Blob(audioChunks, { type: mediaRecorder.mimeType })
}
