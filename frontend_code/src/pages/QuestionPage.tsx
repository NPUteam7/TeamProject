import Heading from '../components/Heading'
import Icon from '../components/Icon'
import type { RecorderStatus } from '../types/service'

interface QuestionPageProps {
  recorderStatus: RecorderStatus
  seconds: number
}

/** 음성 질문을 녹음하는 화면 */
export default function QuestionPage({ recorderStatus, seconds }: QuestionPageProps) {
  const isPreparing = recorderStatus === 'preparing'
  const time = `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`

  return (
    <section className="mx-auto my-auto flex w-full max-w-[930px] shrink-0 flex-col items-center gap-6 rounded-[30px] border border-[#d8e4d1] bg-[#e8f0e2] px-5 py-9 text-center sm:px-8">
      <Heading
        title={isPreparing ? '마이크를 켜고 있어요' : '궁금한 것을 말씀해 주세요'}
        description={isPreparing ? '잠시만 기다려 주세요.' : '말씀이 끝나면 질문하기 버튼을 한 번 더 눌러 주세요.'}
      />
      <div className={`grid size-40 place-items-center rounded-full border-8 border-[#f6f4dc] shadow-[0_0_0_1px_#c7d8bd] ${isPreparing ? 'bg-pine text-white' : 'bg-[#f6db8c] text-pine motion-safe:animate-pulse'}`}><Icon name="mic" size={68}/></div>
      {!isPreparing && <p className="text-[28px] font-bold tabular-nums text-pine">듣고 있어요 <span aria-hidden="true">· {time}</span></p>}
    </section>
  )
}
