// 웹캠, 마이크, 스피커를 사용하는 공통 형식입니다.
// 노트북에 연결한 장치와 백엔드에 연결한 장치가 모두 이 형식을 따릅니다.

/** laptop: 화면이 켜진 노트북에 연결, backend: 백엔드 쪽 기기에 연결 */
export type DeviceLocation = 'laptop' | 'backend'

export interface CameraConnection {
  /** 찍으려는 사진의 순서(0부터). 휴대폰 대신 파일을 쓸 때 보여 줄 쪽을 고르는 데 사용합니다. */
  photoIndex: number
  /** 새 영상이 도착할 때마다 <img>에 표시할 수 있는 이미지 주소를 전달합니다. */
  onFrame: (imageUrl: string) => void
  /** 연결된 뒤에 웹캠이나 서버 연결이 끊어지면 실행합니다. */
  onDisconnect: () => void
  /** 화면을 떠나면 취소됩니다. 이때 영상 수신을 멈춰야 합니다. */
  signal: AbortSignal
}

export interface CameraDevice {
  /** 영상을 받기 시작합니다. 연결에 성공하면 완료됩니다. */
  connectCamera: (connection: CameraConnection) => Promise<void>
  /** 사진을 찍고 이미지 데이터나 사진 번호 등 사진을 구분하는 값을 반환합니다. */
  capturePhoto: (signal: AbortSignal, photoIndex: number) => Promise<string>
}

export interface RecordingConnection {
  /** 말소리가 들리는 동안 계속 실행합니다. 무음 시간을 재는 데 사용합니다. */
  onVoice: () => void
  /** 녹음이 끝나거나 취소되면 취소됩니다. 이때 마이크를 꺼야 합니다. */
  signal: AbortSignal
}

/** 녹음 결과. 노트북은 음성 파일(Blob), 백엔드는 녹음 번호 등의 글자(string)를 사용합니다. */
export type RecordedAudio = Blob | string

export interface MicrophoneDevice {
  /** 녹음을 시작합니다. 마이크가 켜지면 완료됩니다. */
  startRecording: (connection: RecordingConnection) => Promise<void>
  /** 녹음을 끝내고 결과를 반환합니다. */
  finishRecording: (signal: AbortSignal) => Promise<RecordedAudio>
}

export interface SpeechConnection {
  /** 음성이 진행된 정도(0~1)를 전달합니다. 긴 글을 자동으로 내릴 때 사용합니다. */
  onProgress: (progress: number) => void
  /** 음성을 멈추면 취소됩니다. */
  signal: AbortSignal
}

export interface SpeakerDevice {
  /** 글을 음성으로 읽습니다. 끝까지 읽으면 완료됩니다. */
  speakText: (text: string, connection: SpeechConnection) => Promise<void>
}
