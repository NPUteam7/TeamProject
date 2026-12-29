import { buttons, isButtonEnabled } from '../config/buttons'
import type { ButtonNumber, Screen } from '../types/service'
import Icon from './Icon'

interface ButtonBarProps {
  screen: Screen
  onPress: (buttonNumber: ButtonNumber) => void
}

/** 모든 화면 아래에 고정되는 버튼 3개 */
export default function ButtonBar({ screen, onPress }: ButtonBarProps) {
  return (
    <nav aria-label="다정이 버튼" className="shrink-0 border-t border-[#e7e6da] bg-[#fffdf6]">
      <div className="mx-auto grid w-full max-w-[1440px] grid-cols-3 gap-2 px-3 py-3 sm:gap-4 sm:px-8 lg:px-12">
        {buttons.map(({ number, label, icon }) => {
          const isRecordingButton = screen === 'recording' && number === 2
          return (
            <button
              key={number}
              type="button"
              disabled={!isButtonEnabled(number, screen)}
              onClick={() => onPress(number)}
              // Enter 키를 길게 눌러도 한 번만 실행되게 합니다.
              onKeyDown={event => { if (event.repeat) event.preventDefault() }}
              className={`flex min-h-20 flex-col items-center justify-center gap-1 rounded-2xl border-2 px-2 py-2 text-[20px] leading-tight font-bold tracking-[-0.04em] whitespace-nowrap transition-colors sm:flex-row sm:gap-3 sm:text-[28px] disabled:cursor-default disabled:border-[#e0e4da] disabled:bg-[#eef0e8] disabled:text-[#7c897f] ${isRecordingButton ? 'border-[#d9b64f] bg-[#f6db8c] text-pine' : 'border-pine bg-pine text-white hover:border-[#123e2b] hover:bg-[#123e2b]'}`}
            >
              <Icon name={icon} size={30} className="shrink-0"/>
              <span>{number}. {label}</span>
            </button>
          )
        })}
      </div>
    </nav>
  )
}
