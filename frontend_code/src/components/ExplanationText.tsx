import { useEffect, useRef } from 'react'

interface ExplanationTextProps {
  text: string
  /** 음성 설명이 진행된 정도 (0~1) */
  speechProgress: number
}

/** 요약과 답변의 본문. 긴 글은 음성 진행에 맞춰 자동으로 내려갑니다. */
export default function ExplanationText({ text, speechProgress }: ExplanationTextProps) {
  const scrollAreaRef = useRef<HTMLElement>(null)

  useEffect(() => {
    const scrollArea = scrollAreaRef.current
    if (!scrollArea) return
    scrollArea.scrollTo({ top: (scrollArea.scrollHeight - scrollArea.clientHeight) * speechProgress })
  }, [text, speechProgress])

  return (
    <article ref={scrollAreaRef} tabIndex={0} className="min-h-[120px] overflow-y-auto rounded-[22px] border border-[#d8e4d1] bg-[#e8f0e2] px-6 py-6 motion-safe:scroll-smooth sm:px-9 sm:py-7">
      <p className="text-[clamp(26px,2.6vw,34px)] leading-[1.5] font-medium tracking-[-0.04em] break-keep whitespace-pre-line">{text}</p>
    </article>
  )
}
