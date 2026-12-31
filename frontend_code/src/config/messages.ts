import type { CaptureMode } from '../types/service'

/** 카메라가 켜질 때 화면과 음성으로 나오는 안내 */
export const captureGuides: Record<CaptureMode, string> = {
  new: '문서를 네 모서리 안에 놓고, 촬영하기 버튼을 눌러 주세요.',
  retake: '문서를 반듯하게 놓고, 촬영하기 버튼을 다시 눌러 주세요.',
  add: '다음 장을 놓고, 촬영하기 버튼을 눌러 주세요.',
}

/** 화면과 음성에 함께 사용하는 안내 문구 */
export const messages = {
  analyzing: '문서를 읽고 있어요. 잠시만 기다려 주세요.',
  analyzingAll: '문서를 꼼꼼히 읽고 있어요. 1분에서 2분쯤 걸려요. 잠시만 기다려 주세요.',
  answering: '답변을 준비하고 있어요. 잠시만 기다려 주세요.',
  cameraFailed: '카메라를 열 수 없어요. 웹캠이 연결되어 있는지 확인한 뒤 촬영하기 버튼을 다시 눌러 주세요.',
  captureFailed: '사진을 찍지 못했어요. 촬영하기 버튼을 다시 눌러 주세요.',
  fileReady: '파일을 넣었어요. 촬영하기 버튼을 눌러 주세요.',
  fileReadyFirstTwo: '파일을 넣었어요. 앞의 두 쪽만 읽어요. 촬영하기 버튼을 눌러 주세요.',
  fileFailed: '이 파일은 열 수 없어요. PDF나 사진 파일을 골라 주세요.',
  analysisFailed: '문서를 읽지 못했어요. 촬영하기 버튼을 눌러 다시 찍어 주세요.',
  microphoneFailed: '마이크를 사용할 수 없어요. 마이크를 확인한 뒤 질문하기 버튼을 다시 눌러 주세요.',
  noVoice: '말씀을 듣지 못했어요. 질문하기 버튼을 누르고 다시 말씀해 주세요.',
  answerFailed: '답변을 준비하지 못했어요. 질문하기 버튼을 누르고 다시 말씀해 주세요.',
  notConnected: '아직 서비스가 연결되지 않았어요. 관리자에게 문의해 주세요.',
  speechFailed: '소리가 나오지 않아요. 화면의 글을 확인해 주세요.',
}
