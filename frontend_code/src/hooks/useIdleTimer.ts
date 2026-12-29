import { useEffect, useRef } from 'react'
import { IDLE_TIMEOUT_SECONDS } from '../config/settings'

interface IdleTimerOptions {
  /** false이면 타이머를 멈추고, 다시 true가 되면 처음부터 셉니다. */
  isActive: boolean
  /** 값이 바뀔 때마다 타이머를 처음부터 다시 셉니다. */
  activityCount: number
  onTimeout: () => void
}

/** 일정 시간 동안 사용자 입력이 없으면 onTimeout을 실행합니다. */
export function useIdleTimer({ isActive, activityCount, onTimeout }: IdleTimerOptions) {
  const onTimeoutRef = useRef(onTimeout)
  useEffect(() => { onTimeoutRef.current = onTimeout })

  useEffect(() => {
    if (!isActive) return
    let timer: number
    const restart = () => {
      window.clearTimeout(timer)
      timer = window.setTimeout(() => onTimeoutRef.current(), IDLE_TIMEOUT_SECONDS * 1000)
    }
    const userEvents = ['pointerdown', 'keydown', 'wheel', 'touchmove'] as const
    restart()
    userEvents.forEach(name => window.addEventListener(name, restart, { passive: true }))
    return () => {
      window.clearTimeout(timer)
      userEvents.forEach(name => window.removeEventListener(name, restart))
    }
  }, [isActive, activityCount])
}
