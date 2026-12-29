import { useEffect } from 'react'
import type { ButtonNumber } from '../types/service'

/** 키보드 위쪽 숫자키와 오른쪽 숫자패드 */
const keyToButton: Record<string, ButtonNumber | undefined> = {
  Digit1: 1, Digit2: 2, Digit3: 3,
  Numpad1: 1, Numpad2: 2, Numpad3: 3,
}

/**
 * 화면 밖의 버튼 입력을 받아 pressButton을 실행합니다. 지금은 키보드 1, 2, 3만 받습니다.
 * 아두이노 연결 방식이 정해지면 이곳에서 신호를 받아 같은 pressButton을 호출하세요.
 */
export function useButtonInput(pressButton: (buttonNumber: ButtonNumber) => void) {
  useEffect(() => {
    function handleKeyDown(event: KeyboardEvent) {
      // 길게 누를 때 반복되는 입력과 Ctrl+1 같은 단축키는 무시합니다.
      if (event.repeat || event.ctrlKey || event.altKey || event.metaKey) return
      const buttonNumber = keyToButton[event.code]
      if (buttonNumber) pressButton(buttonNumber)
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [pressButton])
}
