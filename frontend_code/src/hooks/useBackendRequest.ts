import { useCallback, useEffect, useRef } from 'react'
import { PROCESSING_TIMEOUT_SECONDS } from '../config/settings'

type RequestResult<T> =
  | { status: 'done'; value: T }
  | { status: 'failed'; error: unknown }
  | { status: 'cancelled' }

/** 백엔드 요청의 시간 제한과 취소를 처리합니다. */
export function useBackendRequest() {
  const currentRequestRef = useRef<AbortController | null>(null)

  /** 진행 중인 요청을 취소합니다. 늦게 도착한 결과도 무시됩니다. */
  const cancel = useCallback(() => {
    currentRequestRef.current?.abort()
    currentRequestRef.current = null
  }, [])

  /** 요청을 실행합니다. 제한 시간을 넘기면 'failed'를 반환합니다. */
  async function run<T>(request: (signal: AbortSignal) => Promise<T>): Promise<RequestResult<T>> {
    cancel()
    const controller = new AbortController()
    currentRequestRef.current = controller
    let timer: number | undefined
    const timeout = new Promise<never>((_, reject) => {
      timer = window.setTimeout(() => reject(new Error('처리 제한 시간 초과')), PROCESSING_TIMEOUT_SECONDS * 1000)
    })
    try {
      const value = await Promise.race([request(controller.signal), timeout])
      return currentRequestRef.current === controller ? { status: 'done', value } : { status: 'cancelled' }
    } catch (error) {
      if (currentRequestRef.current !== controller) return { status: 'cancelled' }
      controller.abort()
      return { status: 'failed', error }
    } finally {
      window.clearTimeout(timer)
    }
  }

  useEffect(() => cancel, [cancel])

  return { run, cancel }
}
