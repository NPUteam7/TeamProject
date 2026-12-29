import { CAMERA_LOCATION, MICROPHONE_LOCATION, SPEAKER_LOCATION } from '../config/settings'
import type { CameraDevice, MicrophoneDevice, SpeakerDevice } from '../types/devices'
import * as backend from './backend'
import * as laptopCamera from './laptop/camera'
import * as laptopMicrophone from './laptop/microphone'
import * as laptopSpeaker from './laptop/speaker'

// config/settings.ts의 설정에 따라 노트북 장치와 백엔드 장치 중 하나를 고릅니다.

export const cameraDevice: CameraDevice = CAMERA_LOCATION === 'laptop' ? laptopCamera : backend
export const microphoneDevice: MicrophoneDevice = MICROPHONE_LOCATION === 'laptop' ? laptopMicrophone : backend
export const speakerDevice: SpeakerDevice = SPEAKER_LOCATION === 'laptop' ? laptopSpeaker : backend
