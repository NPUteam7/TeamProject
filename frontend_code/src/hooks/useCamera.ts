import { useCallback, useEffect, useRef, useState } from 'react'
import { cameraDevice } from '../services/devices'
import type { CameraStatus } from '../types/service'

type StartResult = { status: 'ready' } | { status: 'cancelled' } | { status: 'failed'; error: unknown }

/** 웹캠 영상을 받아오는 기능. 노트북과 백엔드 웹캠에 공통으로 사용합니다. */
export function useCamera() {
  const [status, setStatus] = useState<CameraStatus>('off')
  /** 화면에 표시할 가장 최근 웹캠 영상의 이미지 주소 */
  const [frame, setFrame] = useState<string | null>(null)
  /** 현재 웹캠 연결. 연결을 끊을 때 사용합니다. */
  const connectionRef = useRef<AbortController | null>(null)

  /** 웹캠 연결을 끊고 상태를 초기화합니다. */
  const stop = useCallback(() => {
    connectionRef.current?.abort()
    connectionRef.current = null
    setFrame(null)
    setStatus('off')
  }, [])

  /**
   * 웹캠 영상을 받기 시작합니다. 기다리는 동안 중단했다면 'cancelled'를 반환합니다.
   * 사용 중에 연결이 끊어지면 onDisconnect를 실행합니다.
   */
  async function start(photoIndex: number, onDisconnect: () => void): Promise<StartResult> {
    stop()
    const connection = new AbortController()
    connectionRef.current = connection
    /** 이미 끊은 연결에서 늦게 도착한 신호인지 확인합니다. */
    const isCurrent = () => connectionRef.current === connection
    setStatus('starting')
    try {
      await cameraDevice.connectCamera({
        photoIndex,
        signal: connection.signal,
        onFrame: imageUrl => { if (isCurrent()) setFrame(imageUrl) },
        onDisconnect: () => {
          if (!isCurrent()) return
          stop()
          setStatus('failed')
          onDisconnect()
        },
      })
      if (!isCurrent()) return { status: 'cancelled' }
      setStatus('ready')
      return { status: 'ready' }
    } catch (error) {
      if (!isCurrent()) return { status: 'cancelled' }
      stop()
      setStatus('failed')
      return { status: 'failed', error }
    }
  }

  useEffect(() => stop, [stop])

  return { status, frame, start, stop }
}
