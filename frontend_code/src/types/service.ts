/** 서비스가 가질 수 있는 모든 화면 상태 */
export type Screen = 'home' | 'capture' | 'analyzing' | 'summary' | 'recording' | 'answering' | 'answer'

/** 버튼 번호. 웹 버튼, 키보드, 물리 버튼이 모두 이 번호를 사용합니다. */
export type ButtonNumber = 1 | 2 | 3

/** new: 새 문서, retake: 잘못 찍힌 사진 교체, add: 기존 사진 뒤에 추가 */
export type CaptureMode = 'new' | 'retake' | 'add'

export type CameraStatus = 'off' | 'starting' | 'ready' | 'failed'
export type RecorderStatus = 'idle' | 'preparing' | 'recording'

/** 휴대폰으로 찍는 대신 파일을 쓰는 동작 */
export interface FileActions { chooseFile: () => void; returnToPhone: () => void }

/** 화면을 그리는 데 필요한 값의 모음. 개발자용 미리보기도 같은 형식을 사용합니다. */
export interface ServiceView {
  screen: Screen
  captureMode: CaptureMode
  /** 지금까지 촬영한 사진 수 */
  photoCount: number
  /** 요약 또는 답변의 화면 표시용 텍스트 */
  displayText: string
  /** 촬영 안내나 오류 안내 문구 */
  message: string
  cameraStatus: CameraStatus
  /** 웹캠 영상의 이미지 주소. 아직 받지 못했으면 null입니다. */
  cameraFrame: string | null
  /** 휴대폰 대신 고른 파일을 쓰고 있는지 여부 */
  isUsingFile: boolean
  recorderStatus: RecorderStatus
  recordingSeconds: number
  /** 음성 설명이 진행된 정도 (0~1). 긴 글을 자동으로 내릴 때 사용합니다. */
  speechProgress: number
  /** 이 기기에서 음성을 재생하지 못했는지 여부 */
  speechFailed: boolean
}
