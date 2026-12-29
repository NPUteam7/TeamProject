import type { Explanation } from '../types/backend'

// 개발용 테스트 문구입니다. 실제 분석 결과가 아닙니다.

export const testSummary: Explanation = {
  displayText: '국가건강검진을 받으라는 안내문이에요.\n\n12월 31일까지 가까운 검진 기관에서 받을 수 있어요.\n먼저 전화로 예약하고, 갈 때 신분증을 챙기세요.',
  speechText: '국가건강검진을 받으라는 안내문이에요. 십이월 삼십일일까지 가까운 검진 기관에서 받을 수 있어요. 먼저 전화로 예약하고, 갈 때 신분증을 챙기세요.',
}

export const testLongSummary: Explanation = {
  displayText: Array.from({ length: 12 }, (_, index) => `${index + 1}번째 안내 내용이에요. 긴 요약이 자동으로 내려가는지 확인하는 글이에요.`).join('\n\n'),
  speechText: Array.from({ length: 12 }, (_, index) => `${index + 1}번째 안내 내용이에요.`).join(' '),
}

export const testRetakeGuide: Explanation = {
  displayText: '사진이 흔들려서 글자가 잘 안 보여요. 촬영하기 버튼을 눌러 다시 찍어 주세요.',
  speechText: '사진이 흔들려서 글자가 잘 안 보여요. 문서를 반듯하게 놓고, 촬영하기 버튼을 눌러 다시 찍어 주세요.',
}

export const testAddGuide: Explanation = {
  displayText: '날짜가 적힌 다음 장이 필요해요. 다음 장을 놓고 촬영하기 버튼을 눌러 주세요.',
  speechText: '날짜가 적힌 다음 장이 필요해요. 다음 장을 놓고, 촬영하기 버튼을 눌러 주세요.',
}

export const testAnswer: Explanation = {
  displayText: '검진을 받으러 갈 때는 신분증을 가져가세요.\n\n금식이 필요한지는 예약할 때 검진 기관에 물어보세요.',
  speechText: '검진을 받으러 갈 때는 신분증을 가져가세요. 금식이 필요한지는 예약할 때 검진 기관에 물어보세요.',
}

/** 웹캠 영상을 대신하는 예시 문서 그림 */
export function createTestCameraFrame(seconds: number) {
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" font-family="sans-serif">
    <rect width="1280" height="720" fill="#6f7f73"/>
    <rect x="420" y="50" width="440" height="620" fill="#fffefa"/>
    <text x="640" y="150" font-size="40" font-weight="bold" text-anchor="middle" fill="#30483a">예시 문서</text>
    <path d="M480 230h320M480 290h320M480 350h260M480 410h320M480 470h200" stroke="#c3cec6" stroke-width="16"/>
    <text x="640" y="610" font-size="28" text-anchor="middle" fill="#30483a">테스트 영상 ${seconds}초</text>
  </svg>`
  return `data:image/svg+xml,${encodeURIComponent(svg)}`
}
