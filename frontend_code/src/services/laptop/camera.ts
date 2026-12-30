import { EXCLUDED_CAMERA_NAMES } from '../../config/settings'
import type { CameraConnection } from '../../types/devices'

/** 화면에 영상을 새로 표시하는 간격(밀리초)과 가로 크기 */
const PREVIEW_INTERVAL_MS = 100
const PREVIEW_WIDTH = 960

/** 현재 연결된 웹캠 영상 */
let currentVideo: HTMLVideoElement | null = null

async function getCameras() {
  const devices = await navigator.mediaDevices.enumerateDevices()
  return devices.filter(device => device.kind === 'videoinput')
}

/** 노트북 내장 카메라를 제외하고 연결된 웹캠을 찾습니다. 없으면 오류를 발생시킵니다. */
async function findWebcamId() {
  let cameras = await getCameras()
  // 카메라 권한을 허용하기 전에는 이름을 알 수 없어, 권한을 먼저 받고 바로 끕니다.
  if (cameras.some(camera => !camera.label)) {
    const permissionStream = await navigator.mediaDevices.getUserMedia({ video: true })
    permissionStream.getTracks().forEach(track => track.stop())
    cameras = await getCameras()
  }
  const webcam = cameras.find(({ label }) =>
    label && !EXCLUDED_CAMERA_NAMES.some(name => label.toLowerCase().includes(name.toLowerCase())))
  if (!webcam) throw new Error('연결된 웹캠이 없습니다.')
  return webcam.deviceId
}

/** 현재 영상을 이미지(data URL)로 바꿉니다. */
function createImage(video: HTMLVideoElement, width: number, quality: number) {
  const canvas = document.createElement('canvas')
  canvas.width = width
  canvas.height = Math.round(width * video.videoHeight / video.videoWidth)
  canvas.getContext('2d')?.drawImage(video, 0, 0, canvas.width, canvas.height)
  return canvas.toDataURL('image/jpeg', quality)
}

/** 노트북에 연결된 웹캠을 켭니다. */
export async function connectCamera({ onFrame, onDisconnect, signal }: CameraConnection) {
  const webcamId = await findWebcamId()
  signal.throwIfAborted()
  // 휴대폰 연결 앱(Iriun)이 실제로 보내는 크기입니다. 더 크게 요청하면 화면을 늘려서 줄 뿐이고 느려집니다.
  const stream = await navigator.mediaDevices.getUserMedia({
    video: { deviceId: { exact: webcamId }, width: { ideal: 1920 }, height: { ideal: 1080 } },
  })
  const video = document.createElement('video')
  let previewTimer: number | undefined
  const turnOff = () => {
    window.clearInterval(previewTimer)
    stream.getTracks().forEach(track => track.stop())
    if (currentVideo === video) currentVideo = null
  }
  if (signal.aborted) turnOff()
  signal.throwIfAborted()
  signal.addEventListener('abort', turnOff, { once: true })

  stream.getVideoTracks()[0].onended = onDisconnect
  video.muted = true
  video.playsInline = true
  video.srcObject = stream
  await video.play()
  signal.throwIfAborted()
  currentVideo = video
  const showPreview = () => { if (video.videoWidth) onFrame(createImage(video, PREVIEW_WIDTH, 0.7)) }
  showPreview()
  previewTimer = window.setInterval(showPreview, PREVIEW_INTERVAL_MS)
}

/** 웹캠의 원래 해상도로 사진을 찍습니다. */
export async function capturePhoto() {
  if (!currentVideo?.videoWidth) throw new Error('웹캠 영상이 준비되지 않았습니다.')
  return createImage(currentVideo, currentVideo.videoWidth, 0.9)
}
