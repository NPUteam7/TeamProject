import { useEffect, useRef } from 'react'
import type { ButtonNumber } from '../types/service'

/**
 * 버튼마다 받는 키입니다. 숫자키와 숫자패드는 1, 2, 3을 그대로 씁니다.
 * 글자키는 그 위에 올린 큰 버튼용입니다. 큰 버튼은 여러 키를 함께 누르므로 두 줄, 세 칸씩 묶고 사이를 비웠습니다.
 */
const buttonKeys: Record<ButtonNumber, string[]> = {
  1: ['Digit1', 'Numpad1', 'KeyQ', 'KeyW', 'KeyE', 'KeyA', 'KeyS', 'KeyD'],
  2: ['Digit2', 'Numpad2', 'KeyT', 'KeyY', 'KeyU', 'KeyG', 'KeyH', 'KeyJ'],
  3: ['Digit3', 'Numpad3', 'KeyO', 'KeyP', 'BracketLeft', 'KeyL', 'Semicolon', 'Quote'],
}
const keyToButton = new Map(Object.entries(buttonKeys).flatMap(([button, keys]) =>
  keys.map(key => [key, Number(button) as ButtonNumber] as const)))

/** 화면 밖의 버튼 입력(키보드와 그 위에 올린 큰 버튼)을 받아 pressButton을 실행합니다. */
export function useButtonInput(pressButton: (buttonNumber: ButtonNumber) => void) {
  /** 지금 눌려 있는 키 */
  const heldKeysRef = useRef(new Set<string>())

  useEffect(() => {
    const heldKeys = heldKeysRef.current

    function handleKeyDown(event: KeyboardEvent) {
      // 길게 누를 때 반복되는 입력과 Ctrl+1 같은 단축키는 무시합니다.
      if (event.repeat || event.ctrlKey || event.altKey || event.metaKey) return
      const buttonNumber = keyToButton.get(event.code)
      if (!buttonNumber) return
      // 큰 버튼을 누르고 있는 동안 옆 키가 뒤늦게 눌려도 한 번만 누른 것으로 봅니다.
      const isAlreadyHeld = heldKeys.size > 0
      heldKeys.add(event.code)
      if (!isAlreadyHeld) pressButton(buttonNumber)
    }
    function handleKeyUp(event: KeyboardEvent) {
      heldKeys.delete(event.code)
    }
    // 다른 창으로 옮기면 키를 뗀 신호를 받지 못하므로 모두 뗀 것으로 봅니다.
    function releaseAll() {
      heldKeys.clear()
    }
    window.addEventListener('keydown', handleKeyDown)
    window.addEventListener('keyup', handleKeyUp)
    window.addEventListener('blur', releaseAll)
    return () => {
      window.removeEventListener('keydown', handleKeyDown)
      window.removeEventListener('keyup', handleKeyUp)
      window.removeEventListener('blur', releaseAll)
    }
  }, [pressButton])
}
