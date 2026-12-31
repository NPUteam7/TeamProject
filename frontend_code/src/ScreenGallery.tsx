import { useEffect, useRef, useState } from 'react'
import { previewScreens, type PreviewScreen } from './dev/previewScreens'

const tabletWidth = 1280
const tabletHeight = 800
const servicePath = import.meta.env.BASE_URL
export const galleryPath = `${servicePath}dev/screens`

function TabletFrame({ screen }: { screen: PreviewScreen }) {
  const frame = useRef<HTMLDivElement>(null)
  const [width, setWidth] = useState(0)

  useEffect(() => {
    const element = frame.current
    if (!element) return
    setWidth(element.getBoundingClientRect().width)
    const observer = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width))
    observer.observe(element)
    return () => observer.disconnect()
  }, [])

  return <div ref={frame} className="relative aspect-[16/10] w-full overflow-hidden bg-[#e9eee5]">
    <iframe
      title={screen.name}
      src={`${galleryPath}?preview=${screen.id}`}
      tabIndex={-1}
      aria-hidden="true"
      width={tabletWidth}
      height={tabletHeight}
      style={{ transform: `scale(${width / tabletWidth})` }}
      className="pointer-events-none absolute left-0 top-0 max-w-none origin-top-left border-0 bg-ivory"
    />
  </div>
}

export default function ScreenGallery() {
  const [selected, setSelected] = useState<PreviewScreen | null>(null)
  const dialog = useRef<HTMLDialogElement>(null)

  useEffect(() => {
    const previousTitle = document.title
    document.title = '개발자 화면 모아보기 · 다정이'
    return () => { document.title = previousTitle }
  }, [])

  return <div className="min-h-dvh bg-ivory text-ink">
    <header className="border-b border-[#dee6da] bg-[#fffdf6]">
      <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-8 lg:px-12">
        <div className="flex items-center gap-3"><span className="text-[25px] font-black tracking-[-0.075em] text-pine">다정이</span><span className="rounded-full bg-[#e8f0e2] px-3 py-1.5 text-sm font-bold text-pine">개발자용</span></div>
        <a href={servicePath} className="inline-flex min-h-11 items-center gap-2 rounded-xl border border-[#cad8c7] px-3 text-sm font-bold text-pine hover:bg-[#eaf1e3]"><span aria-hidden="true">←</span> 서비스 열기</a>
      </div>
    </header>
    <main className="mx-auto max-w-[1440px] px-4 py-7 sm:px-8 sm:py-9 lg:px-12">
      <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div className="space-y-2">
          <h1 className="text-[clamp(36px,5vw,56px)] leading-tight font-black tracking-[-0.065em]">화면 모아보기</h1>
          <p className="break-keep text-[17px] leading-relaxed font-medium text-muted">다정이의 이용 흐름과 예외 상태를 확인하세요. ‘크게 보기’를 누르면 선택한 화면을 확대할 수 있어요.</p>
        </div>
        <p className="rounded-full border border-[#d7e2d3] bg-[#edf3e8] px-4 py-2 text-sm font-bold text-pine">{previewScreens.length}개 화면 <span className="mx-1.5" aria-hidden="true">·</span> 1280 × 800 <span className="mx-1.5" aria-hidden="true">·</span> 16:10</p>
      </div>
      <ol className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 lg:gap-5">
        {previewScreens.map((screen, i) => <li key={screen.id} className="min-w-0 rounded-[20px] border border-[#dbe4d7] bg-[#fffdf7] p-2.5 shadow-[0_4px_14px_#22482a0a]">
          <div className="flex flex-wrap items-center justify-between gap-x-2 px-1.5 pb-1.5">
            <h2 className="flex items-center gap-2 text-lg leading-snug font-extrabold tracking-[-0.045em]"><span className="shrink-0 rounded-lg bg-[#e8f0e2] px-1.5 py-1 text-sm tabular-nums text-pine" aria-hidden="true">{String(i + 1).padStart(2, '0')}</span>{screen.name}</h2>
            <button type="button" aria-label={`${screen.name} 크게 보기`} onClick={() => { setSelected(screen); dialog.current?.showModal() }} className="min-h-11 rounded-lg px-2 text-sm font-bold text-pine hover:bg-[#e8f0e2]">크게 보기 <span aria-hidden="true">↗</span></button>
          </div>
          <div className="overflow-hidden rounded-xl border border-[#e1e8dc]"><TabletFrame screen={screen}/></div>
          <p className="px-1.5 pt-2 pb-0.5 text-sm font-medium text-muted">{screen.note}</p>
        </li>)}
      </ol>
    </main>
    <dialog ref={dialog} onClose={() => setSelected(null)} aria-labelledby="gallery-preview-title" className="m-auto max-h-[94dvh] w-[min(95vw,1320px,calc(148dvh-144px))] min-w-[min(95vw,320px)] max-w-none overflow-auto rounded-[22px] border border-[#d8e4d1] bg-[#fffdf6] p-3 text-ink shadow-xl backdrop:bg-[#183829]/65 sm:p-5">
      <div className="mb-3 flex items-center justify-between gap-3">
        <h2 id="gallery-preview-title" className="text-[24px] leading-tight font-black tracking-[-0.055em]">{selected?.name ?? '화면 미리보기'}</h2>
        <button autoFocus type="button" onClick={() => dialog.current?.close()} className="min-h-11 shrink-0 rounded-xl border border-[#cad8c7] px-3 text-sm font-bold text-pine hover:bg-[#e8f0e2]">닫기</button>
      </div>
      {selected && <div className="overflow-hidden rounded-xl border border-[#dbe4d7]"><TabletFrame screen={selected}/></div>}
    </dialog>
  </div>
}
