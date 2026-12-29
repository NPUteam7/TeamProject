import Heading from '../components/Heading'
import Icon from '../components/Icon'
import type { CameraStatus, CaptureMode } from '../types/service'

interface CapturePageProps {
  mode: CaptureMode
  message: string
  cameraStatus: CameraStatus
  /** 웹캠 영상의 이미지 주소 */
  cameraFrame: string | null
}

const titles: Record<CaptureMode, string> = {
  new: '문서를 찍어 주세요',
  retake: '다시 찍어 주세요',
  add: '다음 장을 찍어 주세요',
}

/** 문서 위치를 알려주는 네 모서리 */
const cornerStyles = [
  'top-0 left-0 rounded-tl-xl border-t-4 border-l-4',
  'top-0 right-0 rounded-tr-xl border-t-4 border-r-4',
  'bottom-0 left-0 rounded-bl-xl border-b-4 border-l-4',
  'bottom-0 right-0 rounded-br-xl border-b-4 border-r-4',
]

/** 촬영, 재촬영, 추가 촬영 화면 */
export default function CapturePage({ mode, message, cameraStatus, cameraFrame }: CapturePageProps) {
  return (
    <section className="mx-auto my-auto flex w-full max-w-[930px] shrink-0 flex-col items-center gap-5">
      <Heading title={titles[mode]} description={message}/>
      <div className="relative grid h-[clamp(234px,48vh,460px)] w-full max-w-[820px] place-items-center overflow-hidden rounded-[24px] border border-[#53725c] bg-[#254936]">
        {cameraFrame
          ? <img src={cameraFrame} alt="카메라 미리보기" className="absolute inset-0 size-full object-contain"/>
          : <p className="flex flex-col items-center gap-3 text-2xl font-bold text-white"><Icon name="camera" size={56}/>{cameraStatus === 'failed' ? '카메라를 열 수 없어요' : '카메라를 켜고 있어요'}</p>}
        <div aria-hidden="true" className="pointer-events-none absolute inset-x-[8%] inset-y-5">
          {cornerStyles.map(style => <span key={style} className={`absolute size-9 border-[#ffe092] ${style}`}/>)}
        </div>
      </div>
    </section>
  )
}
