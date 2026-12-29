import { SPEECH_RATE } from '../../config/settings'
import type { SpeechConnection } from '../../types/devices'

const MAX_SENTENCE_LENGTH = 100

/** 긴 글은 브라우저가 중간에 멈출 수 있어 짧은 문장으로 나눕니다. */
function splitIntoSentences(text: string) {
  const sentences: string[] = []
  for (const longSentence of text.split(/(?<=[.!?])\s+|\n+/)) {
    let sentence = ''
    for (const word of longSentence.split(/\s+/)) {
      if (sentence && sentence.length + word.length > MAX_SENTENCE_LENGTH) { sentences.push(sentence); sentence = '' }
      sentence = sentence ? `${sentence} ${word}` : word
    }
    if (sentence) sentences.push(sentence)
  }
  return sentences
}

/** 한 문장을 읽습니다. */
function speakSentence(sentence: string, signal: AbortSignal) {
  return new Promise<void>((resolve, reject) => {
    const utterance = new SpeechSynthesisUtterance(sentence)
    // 종료 신호가 오지 않아도 계속 기다리지 않게 합니다.
    const timer = window.setTimeout(() => reject(new Error('음성 재생 시간 초과')), 10_000 + sentence.length * 600)
    const stopSpeaking = () => { window.clearTimeout(timer); window.speechSynthesis.cancel(); reject(signal.reason) }
    const finish = () => { window.clearTimeout(timer); signal.removeEventListener('abort', stopSpeaking) }

    utterance.lang = 'ko-KR'
    utterance.rate = SPEECH_RATE
    utterance.voice = window.speechSynthesis.getVoices().find(voice => voice.lang.toLowerCase().startsWith('ko')) ?? null
    utterance.onend = () => { finish(); resolve() }
    utterance.onerror = () => { finish(); reject(new Error('음성 재생 실패')) }
    signal.addEventListener('abort', stopSpeaking, { once: true })
    window.speechSynthesis.speak(utterance)
  })
}

/** 브라우저의 한국어 음성으로 글을 읽어 노트북 스피커로 들려줍니다. */
export async function speakText(text: string, { onProgress, signal }: SpeechConnection) {
  const sentences = splitIntoSentences(text)
  for (const [index, sentence] of sentences.entries()) {
    signal.throwIfAborted()
    if (index > 0) onProgress(index / sentences.length)
    await speakSentence(sentence, signal)
  }
}
