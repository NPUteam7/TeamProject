import type { DeviceLocation } from '../types/devices'

// 장치, 시간, 감도 설정입니다. 값만 바꾸면 전체 서비스에 적용됩니다.

// ── 장치를 연결한 곳 ────────────────────────────────
// 'laptop': 화면이 켜진 이 노트북, 'backend': 백엔드 쪽 기기

/** 카메라. 'backend'는 USB로 연결한 휴대폰의 카메라 페이지, 'laptop'은 노트북에 연결한 웹캠입니다. */
export const CAMERA_LOCATION: DeviceLocation = 'backend'

/** 촬영 화면에 'PDF 넣기' 버튼을 보일지 정합니다. 휴대폰으로 찍는 대신 파일로 확인할 때 씁니다. CAMERA_LOCATION이 'backend'일 때만 보입니다. */
export const SHOW_FILE_BUTTON = true

/** 마이크 */
export const MICROPHONE_LOCATION: DeviceLocation = 'laptop'

/** 스피커 */
export const SPEAKER_LOCATION: DeviceLocation = 'laptop'

/**
 * 웹캠을 'laptop'으로 쓸 때 제외할 카메라 이름입니다. 이 단어가 들어간 카메라는 사용하지 않습니다.
 * 'Camera Sensor'와 'USB2.0 HD UVC WebCam'은 팀 노트북의 내장 카메라 이름이고,
 * 'USB2.0 PC CAMERA'는 화질이 낮아(640x480) 쓰지 않는 웹캠입니다. 문서는 연결한 휴대폰으로 찍습니다.
 */
export const EXCLUDED_CAMERA_NAMES = ['Camera Sensor', 'AVStream', 'Integrated', 'Built-in', 'Virtual', 'USB2.0 HD UVC WebCam', 'USB2.0 PC CAMERA']

// ── 시간과 감도 ──────────────────────────────────

/** 사용자 입력이 없을 때 초기 화면으로 돌아가는 시간(초) */
export const IDLE_TIMEOUT_SECONDS = 60

/** 녹음 중 말소리가 없을 때 초기 화면으로 돌아가는 시간(초) */
export const SILENCE_TIMEOUT_SECONDS = 60

/** 문서 분석과 답변 생성을 기다리는 최대 시간(초) */
export const PROCESSING_TIMEOUT_SECONDS = 180

/** 버튼이 연달아 눌리는 것을 막는 간격(밀리초) */
export const BUTTON_COOLDOWN_MS = 500

/** 음성 속도. 1이 보통 속도이며 작을수록 느립니다. */
export const SPEECH_RATE = 0.85

/** 말소리로 판단하는 소리 크기(0~1). 주변이 시끄러우면 값을 올려 주세요. */
export const VOICE_VOLUME_THRESHOLD = 0.02

/** 소리가 대략 이 시간(밀리초) 이상 이어져야 말소리로 판단합니다. */
export const MIN_VOICE_DURATION_MS = 300
