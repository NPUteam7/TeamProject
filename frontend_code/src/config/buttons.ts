import type { IconName } from '../components/Icon'
import type { ButtonNumber, Screen } from '../types/service'

interface ButtonConfig {
  number: ButtonNumber
  label: string
  icon: IconName
  /** 초기 화면에 표시하는 사용 방법 */
  description: string
  /** 이 버튼을 누를 수 있는 화면 */
  enabledScreens: readonly Screen[]
}

/** 고정 버튼 3개의 이름, 설명, 사용 가능한 화면 */
export const buttons: readonly ButtonConfig[] = [
  { number: 1, label: '촬영하기', icon: 'camera', description: '문서를 찍으면 쉽게 설명해 드려요.', enabledScreens: ['home', 'capture', 'summary', 'answer'] },
  { number: 2, label: '질문하기', icon: 'mic', description: '누르고 말한 뒤, 한 번 더 눌러 주세요.', enabledScreens: ['summary', 'recording', 'answer'] },
  { number: 3, label: '다시 듣기', icon: 'sound', description: '방금 들은 설명을 다시 들려드려요.', enabledScreens: ['summary', 'answer'] },
]

/** 현재 화면에서 해당 버튼을 누를 수 있는지 확인합니다. */
export function isButtonEnabled(buttonNumber: ButtonNumber, screen: Screen) {
  return buttons.some(button => button.number === buttonNumber && button.enabledScreens.includes(screen))
}
