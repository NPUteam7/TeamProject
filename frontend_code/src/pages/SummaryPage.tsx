import ExplanationText from '../components/ExplanationText'
import Heading from '../components/Heading'

interface SummaryPageProps {
  /** 백엔드에서 받은 화면 표시용 요약 */
  text: string
  message: string
  speechProgress: number
}

/** 문서 요약 화면 */
export default function SummaryPage({ text, message, speechProgress }: SummaryPageProps) {
  return (
    <section className="mx-auto my-auto flex min-h-0 w-full max-w-[1040px] flex-col gap-4">
      <Heading title="문서 내용을 알려드릴게요" description={message || '궁금한 것이 있으면 질문하기 버튼을 눌러 주세요.'}/>
      <ExplanationText text={text} speechProgress={speechProgress}/>
    </section>
  )
}
