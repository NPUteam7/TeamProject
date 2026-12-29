/** 화면 제목과 안내 문장 */
export default function Heading({ title, description }: { title: string; description?: string }) {
  return (
    <div className="shrink-0 space-y-2 text-center break-keep">
      <h1 className="text-[clamp(36px,4vw,50px)] leading-[1.18] font-black tracking-[-0.065em] text-ink">{title}</h1>
      {description && <p role="status" className="text-2xl leading-snug font-medium text-muted">{description}</p>}
    </div>
  )
}
