import { useCallback, useEffect, useRef, useState } from 'react'
import { SILENCE_TIMEOUT_SECONDS } from '../config/settings'
import { microphoneDevice } from '../services/devices'
import type { RecorderStatus } from '../types/service'

type StartResult = { status: 'recording' } | { status: 'cancelled' } | { status: 'failed'; error: unknown }

/** 질문 음성을 녹음하는 기능. 노트북과 백엔드 마이크에 공통으로 사용합니다. */
export function useRecorder() {
  const [status, setStatus] = useState<RecorderStatus>('idle')
  const [elapsedSeconds, setElapsedSeconds] = useState(0)
  /** 현재 녹음 연결. 마이크를 끌 때 사용합니다. */
  const connectionRef = useRef<AbortController | null>(null)
  const timerRef = useRef<number | undefined>(undefined)
  /** 이번 녹음에서 말소리가 한 번이라도 들렸는지 여부 */
  const hasVoiceRef = useRef(false)

  /** 녹음을 버리고 마이크를 끕니다. */
  const cancel = useCallback(() => {
    connectionRef.current?.abort()
    connectionRef.current = null
    window.clearInterval(timerRef.current)
    setStatus('idle')
    setElapsedSeconds(0)
  }, [])

  /** 녹음을 시작합니다. 오랫동안 말소리가 없으면 onSilence를 실행합니다. */
  async function start(onSilence: () => void): Promise<StartResult> {
    cancel()
    const connection = new AbortController()
    connectionRef.current = connection
    const isCurrent = () => connectionRef.current === connection
    let lastVoiceTime = Date.now()
    hasVoiceRef.current = false
    setStatus('preparing')
    try {
      await microphoneDevice.startRecording({
        signal: connection.signal,
        onVoice: () => {
          if (!isCurrent()) return
          hasVoiceRef.current = true
          lastVoiceTime = Date.now()
        },
      })
      if (!isCurrent()) return { status: 'cancelled' }
      const startTime = Date.now()
      lastVoiceTime = startTime
      timerRef.current = window.setInterval(() => {
        setElapsedSeconds(Math.floor((Date.now() - startTime) / 1000))
        if (Date.now() - lastVoiceTime >= SILENCE_TIMEOUT_SECONDS * 1000) onSilence()
      }, 250)
      setStatus('recording')
      return { status: 'recording' }
    } catch (error) {
      if (!isCurrent()) return { status: 'cancelled' }
      cancel()
      return { status: 'failed', error }
    }
  }

  /** 녹음을 끝내고 음성 파일 또는 녹음 번호를 반환합니다. */
  async function finish(signal: AbortSignal) {
    const connection = connectionRef.current
    window.clearInterval(timerRef.current)
    try {
      return await microphoneDevice.finishRecording(signal)
    } finally {
      if (connectionRef.current === connection) cancel()
    }
  }

  const hasVoice = () => hasVoiceRef.current

  useEffect(() => cancel, [cancel])

  return { status, elapsedSeconds, start, finish, cancel, hasVoice }
}
