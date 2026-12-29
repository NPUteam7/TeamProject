import { MIN_VOICE_DURATION_MS, VOICE_VOLUME_THRESHOLD } from '../../config/settings'

const CHECK_INTERVAL_MS = 100

/**
 * 마이크 소리 크기로 말소리가 있는지 확인하고, 있으면 onVoice를 실행합니다.
 * 말의 내용은 인식하지 않습니다. 반환된 함수를 실행하면 확인을 멈춥니다.
 */
export function startVoiceDetection(stream: MediaStream, onVoice: () => void) {
  const audioContext = new AudioContext()
  const analyser = audioContext.createAnalyser()
  const samples = new Float32Array(analyser.fftSize)
  audioContext.createMediaStreamSource(stream).connect(analyser)
  void audioContext.resume()

  let loudDuration = 0
  const timer = window.setInterval(() => {
    analyser.getFloatTimeDomainData(samples)
    const volume = Math.sqrt(samples.reduce((sum, sample) => sum + sample * sample, 0) / samples.length)
    // 버튼 누르는 소리처럼 짧은 소리는 말소리로 보지 않습니다.
    // 음절 사이에 잠깐 조용해질 수 있으므로, 작아질 때는 절반씩만 줄입니다.
    loudDuration = volume > VOICE_VOLUME_THRESHOLD
      ? Math.min(loudDuration + CHECK_INTERVAL_MS, MIN_VOICE_DURATION_MS)
      : Math.max(loudDuration - CHECK_INTERVAL_MS / 2, 0)
    if (loudDuration >= MIN_VOICE_DURATION_MS) onVoice()
  }, CHECK_INTERVAL_MS)

  return () => { window.clearInterval(timer); void audioContext.close() }
}
