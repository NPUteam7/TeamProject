import { captureGuides, messages } from '../config/messages'
import type { ServiceView } from '../types/service'
import { createTestCameraFrame, testAddGuide, testAnswer, testLongSummary, testRetakeGuide, testSummary } from './testData'

/** 미리보기의 기본값. 각 화면에서 필요한 값만 바꿔 사용합니다. */
const defaultView: ServiceView = {
  screen: 'home',
  captureMode: 'new',
  photoCount: 0,
  displayText: '',
  message: '',
  cameraStatus: 'off',
  cameraFrame: null,
  isUsingFile: false,
  recorderStatus: 'idle',
  recordingSeconds: 0,
  speechProgress: 0,
  speechFailed: false,
}

export interface PreviewScreen { id: string; name: string; note: string; view: ServiceView }

function createPreview(id: string, name: string, note: string, view: Partial<ServiceView>): PreviewScreen {
  return { id, name, note, view: { ...defaultView, ...view } }
}

/** 개발자용 화면 모아보기에 표시할 화면 목록 */
export const previewScreens = [
  createPreview('home', '초기 화면', '서비스 소개와 버튼 3개의 사용 방법', { screen: 'home' }),
  createPreview('capture', '문서 촬영 화면', '웹캠 영상과 촬영 안내', { screen: 'capture', cameraFrame: createTestCameraFrame(0), message: captureGuides.new }),
  createPreview('retake', '재촬영 화면', '잘못 찍힌 사진을 교체', { screen: 'capture', captureMode: 'retake', cameraFrame: createTestCameraFrame(0), photoCount: 1, message: testRetakeGuide.displayText }),
  createPreview('add', '추가 촬영 화면', '기존 사진을 유지하고 한 장 추가', { screen: 'capture', captureMode: 'add', cameraFrame: createTestCameraFrame(0), photoCount: 1, message: testAddGuide.displayText }),
  createPreview('camera-error', '카메라 오류 화면', '카메라를 열 수 없을 때의 안내', { screen: 'capture', cameraStatus: 'failed', message: messages.cameraFailed }),
  createPreview('analyzing', '문서 분석 화면', '모든 버튼 비활성화', { screen: 'analyzing', photoCount: 1 }),
  createPreview('summary', '문서 요약 화면', '전달받은 요약을 그대로 표시', { screen: 'summary', displayText: testSummary.displayText }),
  createPreview('long-summary', '긴 요약 화면', '음성 진행에 맞춰 자동 스크롤', { screen: 'summary', displayText: testLongSummary.displayText }),
  createPreview('recording', '음성 질문 화면', '녹음 중이며 질문하기만 활성화', { screen: 'recording', recorderStatus: 'recording', recordingSeconds: 5 }),
  createPreview('answering', '답변 생성 화면', '모든 버튼 비활성화', { screen: 'answering', photoCount: 1 }),
  createPreview('answer', '질문 답변 화면', '답변 표시와 추가 질문 안내', { screen: 'answer', displayText: testAnswer.displayText }),
  createPreview('answer-error', '질문 실패 화면', '말소리가 없을 때 직전 화면에서 안내', { screen: 'summary', displayText: testSummary.displayText, message: messages.noVoice }),
]

export function findPreview(id: string | null) {
  return previewScreens.find(preview => preview.id === id)
}
