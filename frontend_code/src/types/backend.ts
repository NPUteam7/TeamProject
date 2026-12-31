import type { RecordedAudio } from './devices'

// 앱 내부에서 사용하는 데이터 형식입니다. 확정된 백엔드 API 명세가 아닙니다.
// 실제 응답 형식이 다르면 services/backend.ts에서 이 형식으로 바꿔 주세요.

/** 화면에 보여줄 글과 소리로 읽을 글을 따로 담습니다. */
export interface Explanation {
  displayText: string
  speechText: string
}

export type AnalysisResult =
  /** 요약 완료 */
  | ({ status: 'complete' } & Explanation)
  /** photoIndex번째(0부터 시작) 사진을 다시 찍어야 함 */
  | ({ status: 'retake'; photoIndex: number } & Explanation)
  /** 기존 사진은 그대로 두고 한 장을 더 찍어야 함 */
  | ({ status: 'add' } & Explanation)

export interface QuestionRequest {
  /** 녹음된 질문. 노트북 마이크는 음성 파일, 백엔드 마이크는 녹음 번호 등입니다. */
  audio: RecordedAudio
  /** 질문 대상 문서의 사진. capturePhoto가 반환한 값입니다. */
  photos: string[]
}
