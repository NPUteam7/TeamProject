import { useRef, useState } from 'react'
import { isButtonEnabled } from '../config/buttons'
import { captureGuides, messages } from '../config/messages'
import { BUTTON_COOLDOWN_MS, CAMERA_LOCATION, SHOW_FILE_BUTTON } from '../config/settings'
import {
  analyzeDocument, answerQuestion, BackendGuideError, BackendNotConnectedError, endSession,
  isUsingDocumentFile, isUsingTestData, loadDocumentFile, stopDocumentFile,
} from '../services/backend'
import { cameraDevice } from '../services/devices'
import { pickFile } from '../services/laptop/filePicker'
import type { Explanation } from '../types/backend'
import type { ButtonNumber, CaptureMode, Screen, ServiceView } from '../types/service'
import { useBackendRequest } from './useBackendRequest'
import { useCamera } from './useCamera'
import { useIdleTimer } from './useIdleTimer'
import { useRecorder } from './useRecorder'
import { useSpeech } from './useSpeech'

/** 다음 사진의 촬영 종류와 저장할 위치 */
interface CaptureTarget { mode: CaptureMode; photoIndex: number }

const newDocumentTarget: CaptureTarget = { mode: 'new', photoIndex: 0 }

/** 파일은 백엔드가 카메라 대신 보여 주므로 카메라가 백엔드 쪽일 때만 쓸 수 있습니다. */
const canUseFile = SHOW_FILE_BUTTON && CAMERA_LOCATION === 'backend' && !isUsingTestData

/** 화면 이동과 버튼 동작을 관리하는 서비스의 중심 */
export function useDajeongService() {
  const [screen, setScreen] = useState<Screen>('home')
  const [photos, setPhotos] = useState<string[]>([])
  const [captureTarget, setCaptureTarget] = useState(newDocumentTarget)
  /** 가장 최근의 요약 또는 답변. 다시 듣기 버튼이 이 내용을 읽습니다. */
  const [explanation, setExplanation] = useState<(Explanation & { screen: 'summary' | 'answer' }) | null>(null)
  const [message, setMessage] = useState('')
  const [isUsingFile, setIsUsingFile] = useState(false)
  const [isPickingFile, setIsPickingFile] = useState(false)
  /** 버튼을 누른 횟수. 바뀔 때마다 미사용 타이머가 다시 시작됩니다. */
  const [activityCount, setActivityCount] = useState(0)
  const lastPressTimeRef = useRef(0)

  const camera = useCamera()
  const speech = useSpeech()
  const recorder = useRecorder()
  const backend = useBackendRequest()

  /** 안내를 화면에 표시하고 음성으로 읽습니다. */
  function announce(displayText: string, speechText = displayText) {
    setMessage(displayText)
    void speech.speak(speechText)
  }

  /** 모든 기능과 데이터를 지우고 초기 화면으로 돌아갑니다. */
  function resetToHome() {
    backend.cancel()
    endSession()
    camera.stop()
    recorder.cancel()
    speech.stop()
    setPhotos([])
    setCaptureTarget(newDocumentTarget)
    setExplanation(null)
    setMessage('')
    setScreen('home')
  }

  // ── 문서 촬영과 요약 ──────────────────────────────

  /** 촬영 화면을 열고 웹캠 영상을 자동으로 받아옵니다. */
  async function openCapture(target: CaptureTarget, displayText = captureGuides[target.mode], speechText = displayText) {
    setCaptureTarget(target)
    setScreen('capture')
    announce(displayText, speechText)
    if (canUseFile) void isUsingDocumentFile().then(setIsUsingFile, () => {})
    const result = await camera.start(target.photoIndex, () => announce(messages.cameraFailed))
    if (result.status === 'failed') announce(getErrorMessage(result.error, messages.cameraFailed))
  }

  function startNewDocument() {
    setPhotos([])
    setExplanation(null)
    void openCapture(newDocumentTarget)
  }

  /** 웹캠으로 사진을 찍고 확인 화면 없이 바로 분석합니다. */
  async function captureDocument() {
    if (camera.status === 'starting') return
    if (camera.status !== 'ready') { void openCapture(captureTarget); return }
    setScreen('analyzing')
    announce(messages.analyzing)
    const response = await backend.run(signal => cameraDevice.capturePhoto(signal, captureTarget.photoIndex))
    if (response.status === 'cancelled') return
    camera.stop()
    if (response.status === 'failed') {
      void openCapture(captureTarget, getErrorMessage(response.error, messages.captureFailed))
      return
    }
    // 재촬영은 기존 사진을 교체하고, 추가 촬영은 마지막에 덧붙입니다.
    const updatedPhotos = [...photos]
    updatedPhotos[captureTarget.photoIndex] = response.value
    setPhotos(updatedPhotos)
    void analyzePhotos(updatedPhotos)
  }

  /** 사진을 분석한 뒤 결과에 따라 요약, 재촬영, 추가 촬영으로 이동합니다. */
  async function analyzePhotos(documentPhotos: string[]) {
    const lastIndex = documentPhotos.length - 1
    // 앞면만 찍었을 때는 바로 끝나고, 모두 찍은 뒤에 오래 걸립니다.
    if (lastIndex > 0) announce(messages.analyzingAll)
    const response = await backend.run(signal => analyzeDocument(documentPhotos, signal))
    if (response.status === 'cancelled') return
    if (response.status === 'failed') {
      void openCapture({ mode: 'retake', photoIndex: lastIndex }, getErrorMessage(response.error, messages.analysisFailed))
      return
    }
    const result = response.value
    if (result.status === 'complete') showExplanation('summary', result)
    else if (result.status === 'add') void openCapture({ mode: 'add', photoIndex: documentPhotos.length }, result.displayText, result.speechText)
    else {
      const photoIndex = documentPhotos[result.photoIndex] ? result.photoIndex : lastIndex
      void openCapture({ mode: 'retake', photoIndex }, result.displayText, result.speechText)
    }
  }

  // ── 휴대폰 대신 파일 쓰기 ───────────────────────────

  /** 고른 파일을 카메라 대신 보여 주고 앞면부터 다시 찍습니다. */
  async function chooseFile() {
    if (isPickingFile) return
    setIsPickingFile(true)
    const file = await pickFile('.pdf,image/jpeg,image/png')
    setIsPickingFile(false)
    if (!file) return
    const response = await backend.run(signal => loadDocumentFile(file, signal))
    if (response.status === 'failed') announce(getErrorMessage(response.error, messages.fileFailed))
    if (response.status === 'done') {
      setPhotos([])
      void openCapture(newDocumentTarget, response.value > 2 ? messages.fileReadyFirstTwo : messages.fileReady)
    }
  }

  /** 파일을 그만 쓰고 휴대폰으로 앞면부터 다시 찍습니다. */
  async function returnToPhone() {
    const response = await backend.run(stopDocumentFile)
    if (response.status === 'failed') announce(getErrorMessage(response.error, messages.cameraFailed))
    if (response.status === 'done') startNewDocument()
  }

  // ── 질문과 답변 ──────────────────────────────────

  async function startQuestion() {
    speech.stop()
    setMessage('')
    setScreen('recording')
    const result = await recorder.start(resetToHome)
    if (result.status === 'failed') returnToExplanation(getErrorMessage(result.error, messages.microphoneFailed))
  }

  /** 녹음을 끝내고 답변을 받아옵니다. */
  async function finishQuestion() {
    if (recorder.status !== 'recording') return
    if (!recorder.hasVoice()) {
      recorder.cancel()
      returnToExplanation(messages.noVoice)
      return
    }
    setScreen('answering')
    announce(messages.answering)
    const response = await backend.run(async signal => {
      const audio = await recorder.finish(signal)
      return answerQuestion({ audio, photos }, signal)
    })
    if (response.status === 'done') showExplanation('answer', response.value)
    if (response.status === 'failed') {
      recorder.cancel()
      returnToExplanation(getErrorMessage(response.error, messages.answerFailed))
    }
  }

  /** 요약 또는 답변을 표시하고 자동으로 읽습니다. */
  function showExplanation(nextScreen: 'summary' | 'answer', { displayText, speechText }: Explanation) {
    setExplanation({ screen: nextScreen, displayText, speechText })
    setMessage('')
    setScreen(nextScreen)
    void speech.speak(speechText)
  }

  /** 질문에 실패하면 직전의 요약 또는 답변 화면으로 돌아가 안내합니다. */
  function returnToExplanation(errorMessage: string) {
    if (explanation) setScreen(explanation.screen)
    announce(errorMessage)
  }

  function replayExplanation() {
    setMessage('')
    if (explanation) void speech.speak(explanation.speechText)
  }

  // ── 버튼과 자동 초기화 ────────────────────────────

  /** 웹 버튼, 키보드, 물리 버튼이 모두 호출하는 공통 함수 */
  function pressButton(buttonNumber: ButtonNumber) {
    const now = Date.now()
    if (!isButtonEnabled(buttonNumber, screen) || now - lastPressTimeRef.current < BUTTON_COOLDOWN_MS) return
    lastPressTimeRef.current = now
    setActivityCount(count => count + 1)

    if (buttonNumber === 1) screen === 'capture' ? void captureDocument() : startNewDocument()
    if (buttonNumber === 2) void (screen === 'recording' ? finishQuestion() : startQuestion())
    if (buttonNumber === 3) replayExplanation()
  }

  // 녹음 중에는 useRecorder의 무음 시간을 사용하고, 마이크 허용을 기다릴 때만 이 타이머를 씁니다.
  const isWaitingForUser = ['capture', 'summary', 'answer'].includes(screen) || recorder.status === 'preparing'
  useIdleTimer({ isActive: isWaitingForUser && !speech.isSpeaking && !isPickingFile, activityCount, onTimeout: resetToHome })

  const view: ServiceView = {
    screen,
    captureMode: captureTarget.mode,
    photoCount: photos.length,
    displayText: explanation?.displayText ?? '',
    message,
    cameraStatus: camera.status,
    cameraFrame: camera.frame,
    isUsingFile,
    recorderStatus: recorder.status,
    recordingSeconds: recorder.elapsedSeconds,
    speechProgress: speech.progress,
    speechFailed: speech.hasFailed,
  }

  return { view, pressButton, fileActions: canUseFile ? { chooseFile, returnToPhone } : undefined }
}

function getErrorMessage(error: unknown, defaultMessage: string) {
  if (error instanceof BackendNotConnectedError) return messages.notConnected
  return error instanceof BackendGuideError ? error.message : defaultMessage
}
