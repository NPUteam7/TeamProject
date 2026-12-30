import { useEffect, useState } from 'react'
import Heading from '../components/Heading'
import Mascot from '../components/Mascot'

interface LoadingPageProps {
  /** analyzing: 문서 분석 중, answering: 답변 생성 중 */
  task: 'analyzing' | 'answering'
  photoCount: number
}

/** 문서 분석과 답변 생성을 기다리는 화면 */
export default function LoadingPage({ task, photoCount }: LoadingPageProps) {
  const title = task === 'analyzing' ? '문서를 읽고 있어요' : '답변을 준비하고 있어요'
  const description = task === 'analyzing' && photoCount > 1
    ? `문서 ${photoCount}장을 함께 읽고 있어요. 잠시만 기다려 주세요.`
    : '잠시만 기다려 주세요.'
  // 앞면만 찍었을 때는 바로 끝나므로 모두 찍은 뒤에만 시간을 보여 줍니다.
  const isLong = task === 'answering' || photoCount > 1
  const [seconds, setSeconds] = useState(0)

  useEffect(() => {
    const startedAt = Date.now()
    const timer = window.setInterval(() => setSeconds(Math.floor((Date.now() - startedAt) / 1000)), 1000)
    return () => window.clearInterval(timer)
  }, [])

  return (
    <section className="mx-auto my-auto flex w-full max-w-[930px] shrink-0 flex-col items-center gap-4 rounded-[30px] border border-[#d8e4d1] bg-[#e8f0e2] px-4 py-6 text-center sm:px-8">
      <Mascot className="max-w-[335px] motion-safe:animate-float"/>
      <Heading title={title} description={description}/>
      <div aria-hidden="true" className="flex gap-2.5 py-1">
        {[0, 160, 320].map(delay => <span key={delay} style={{ animationDelay: `${delay}ms` }} className="size-3 rounded-full bg-[#3e7551] motion-safe:animate-pulse"/>)}
      </div>
      {isLong && <p className="text-xl font-bold tabular-nums text-muted">{seconds}초 지났어요. 보통 {task === 'analyzing' ? '1분에서 2분' : '10초에서 20초'}쯤 걸려요.</p>}
    </section>
  )
}
