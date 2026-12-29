import { useCallback, useEffect, useRef, useState } from 'react'
import { speakerDevice } from '../services/devices'

/** 글을 음성으로 읽어주는 기능. 노트북과 백엔드 스피커에 공통으로 사용합니다. */
export function useSpeech() {
  const [isSpeaking, setIsSpeaking] = useState(false)
  const [hasFailed, setHasFailed] = useState(false)
  const [progress, setProgress] = useState(0)
  /** 재생 중인 음성. 멈추거나 이전 음성을 구분할 때 사용합니다. */
  const currentSpeechRef = useRef<AbortController | null>(null)

  /** 음성을 멈춥니다. */
  const stop = useCallback(() => {
    currentSpeechRef.current?.abort()
    currentSpeechRef.current = null
    setIsSpeaking(false)
  }, [])

  /** 재생 중인 음성을 멈추고 새 글을 처음부터 읽습니다. */
  async function speak(text: string) {
    stop()
    const currentSpeech = new AbortController()
    currentSpeechRef.current = currentSpeech
    const isCurrent = () => currentSpeechRef.current === currentSpeech
    setProgress(0)
    setHasFailed(false)
    setIsSpeaking(true)

    let timer: number | undefined
    // 응답이 없어도 자동 초기화 타이머가 계속 멈춰 있지 않게 시간을 제한합니다.
    const timeout = new Promise<never>((_, reject) => {
      timer = window.setTimeout(() => reject(new Error('음성 재생 시간 초과')), 15_000 + text.length * 600)
    })
    try {
      await Promise.race([
        speakerDevice.speakText(text, { signal: currentSpeech.signal, onProgress: value => { if (isCurrent()) setProgress(value) } }),
        timeout,
      ])
      if (isCurrent()) setProgress(1)
    } catch {
      if (isCurrent()) setHasFailed(true)
    } finally {
      window.clearTimeout(timer)
      if (isCurrent()) stop()
    }
  }

  useEffect(() => stop, [stop])

  return { isSpeaking, hasFailed, progress, speak, stop }
}
