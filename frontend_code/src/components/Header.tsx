import Icon from './Icon'

/** 모든 화면의 상단. 테스트 데이터를 쓸 때는 오른쪽에 표시합니다. */
export default function Header({ showTestBadge }: { showTestBadge: boolean }) {
  return (
    <header className="shrink-0 border-b border-[#e7e6da] bg-[#fffdf6]">
      <div className="mx-auto flex min-h-[72px] w-full max-w-[1440px] items-center justify-between gap-3 px-4 sm:px-8 lg:px-12">
        <div className="flex items-center gap-3">
          <span className="grid size-12 shrink-0 place-items-center rounded-[16px] bg-pine text-[#fff9da]"><Icon name="sprout" size={29}/></span>
          <span className="text-[30px] leading-none font-black tracking-[-0.08em] text-pine">다정이</span>
        </div>
        {showTestBadge && <span className="rounded-full bg-[#f9edbd] px-4 py-2 text-[15px] font-bold text-[#4d492e]">개발용 테스트 데이터</span>}
      </div>
    </header>
  )
}
