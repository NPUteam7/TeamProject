import Icon from '../components/Icon'
import Mascot from '../components/Mascot'
import { buttons } from '../config/buttons'

/** 초기 화면: 서비스 소개와 버튼 3개의 사용 방법 */
export default function HomePage() {
  return (
    <div className="my-auto shrink-0">
      <section className="relative grid items-center overflow-hidden rounded-[30px] border border-[#d8e4d1] bg-[#e8f0e2] px-6 pt-8 pb-2 sm:px-10 lg:grid-cols-[1fr_1.02fr] lg:px-[54px] lg:py-4">
        <div>
          <div className="mb-4 inline-flex items-center gap-2 rounded-full bg-[#f9edbd] px-4 py-2 text-[16px] leading-tight font-bold text-[#4d492e]"><Icon name="sparkle" size={17}/> 어르신을 위한 문서 안내</div>
          <h1 className="text-[clamp(44px,5.3vw,76px)] leading-[1.1] font-black tracking-[-0.075em]">안녕하세요,<br/><span className="text-[#2c6347]">다정이예요!</span></h1>
          <p className="mt-5 text-2xl leading-[1.55] font-medium tracking-[-0.045em] break-keep text-muted">안내문이나 고지서를 쉬운 말로 알려드릴게요.<br/><strong className="font-extrabold text-pine">촬영하기 버튼을 누르면 시작해요.</strong></p>
        </div>
        <Mascot className="mx-auto max-w-[420px]"/>
      </section>
      <ol aria-label="버튼 사용 방법" className="mt-4 grid gap-3 lg:grid-cols-3 lg:gap-4">
        {buttons.map(({ number, label, icon, description }) => (
          <li key={number} className="flex min-h-[106px] items-center gap-3.5 rounded-[22px] border border-[#e5e6d9] bg-[#fffdf7] px-4 py-4 xl:px-5">
            <span className={`grid size-[56px] shrink-0 place-items-center rounded-[17px] text-pine ${number === 2 ? 'bg-[#f8efcf]' : 'bg-[#eaf1e3]'}`}><Icon name={icon} size={28}/></span>
            <div className="min-w-0">
              <h2 className="text-[24px] leading-tight font-extrabold tracking-[-0.06em]"><span className="mr-1.5 text-[#477353]">{number}.</span>{label}</h2>
              <p className="mt-1 text-[21px] leading-snug font-medium tracking-[-0.055em] break-keep text-muted">{description}</p>
            </div>
          </li>
        ))}
      </ol>
    </div>
  )
}
