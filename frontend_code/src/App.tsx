import ButtonBar from './components/ButtonBar'
import Header from './components/Header'
import { messages } from './config/messages'
import { useButtonInput } from './hooks/useButtonInput'
import { useDajeongService } from './hooks/useDajeongService'
import AnswerPage from './pages/AnswerPage'
import CapturePage from './pages/CapturePage'
import HomePage from './pages/HomePage'
import LoadingPage from './pages/LoadingPage'
import QuestionPage from './pages/QuestionPage'
import SummaryPage from './pages/SummaryPage'
import { isUsingTestData } from './services/backend'
import type { ButtonNumber, FileActions, ServiceView } from './types/service'

interface AppLayoutProps {
  view: ServiceView
  showTestBadge: boolean
  onPress: (buttonNumber: ButtonNumber) => void
  /** 없으면 'PDF 넣기' 버튼을 보이지 않습니다. */
  fileActions?: FileActions
}

/** 화면 상태에 맞는 페이지를 배치합니다. 개발자용 미리보기에서도 사용합니다. */
export function AppLayout({ view, showTestBadge, onPress, fileActions }: AppLayoutProps) {
  const { screen, displayText, message, speechProgress } = view

  return (
    <div className="flex h-dvh flex-col bg-ivory font-sans text-ink">
      <Header showTestBadge={showTestBadge}/>
      <main className="mx-auto flex min-h-0 w-full max-w-[1440px] flex-1 flex-col overflow-y-auto px-4 py-4 sm:px-8 lg:px-12">
        {screen === 'home' && <HomePage/>}
        {screen === 'capture' && <CapturePage mode={view.captureMode} message={message} cameraStatus={view.cameraStatus} cameraFrame={view.cameraFrame} isUsingFile={view.isUsingFile} fileActions={fileActions}/>}
        {(screen === 'analyzing' || screen === 'answering') && <LoadingPage task={screen} photoCount={view.photoCount}/>}
        {screen === 'summary' && <SummaryPage text={displayText} message={message} speechProgress={speechProgress}/>}
        {screen === 'recording' && <QuestionPage recorderStatus={view.recorderStatus} seconds={view.recordingSeconds}/>}
        {screen === 'answer' && <AnswerPage text={displayText} message={message} speechProgress={speechProgress}/>}
      </main>
      {view.speechFailed && screen !== 'home' && <p role="status" className="shrink-0 px-4 pb-2 text-center text-xl font-bold text-pine">{messages.speechFailed}</p>}
      <ButtonBar screen={screen} onPress={onPress}/>
    </div>
  )
}

/** 실제 서비스 */
export default function App() {
  const { view, pressButton, fileActions } = useDajeongService()
  useButtonInput(pressButton)
  return <AppLayout view={view} showTestBadge={isUsingTestData} onPress={pressButton} fileActions={fileActions}/>
}
