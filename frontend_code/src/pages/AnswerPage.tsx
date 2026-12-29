import ExplanationText from '../components/ExplanationText'
import Heading from '../components/Heading'

interface AnswerPageProps {
  /** 백엔드에서 받은 화면 표시용 답변 */
  text: string
  message: string
  speechProgress: number
}

/** 질문에 대한 답변 화면 */
export default function AnswerPage({ text, message, speechProgress }: AnswerPageProps) {
  return (
    <section className="mx-auto my-auto flex min-h-0 w-full max-w-[1040px] flex-col gap-4">
      <Heading title="다정이가 답해 드려요" description={message || '더 궁금하면 질문하기 버튼을 다시 눌러 주세요.'}/>
      <ExplanationText text={text} speechProgress={speechProgress}/>
    </section>
  )
}
