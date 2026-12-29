/** 선 모양 아이콘 모음 */
const icons = {
  sprout: <path d="M12 21v-9m0 3C6 15 4 11 4 6c5 0 8 2 8 7m0 0c0-5 3-8 8-8 0 5-3 8-8 8"/>,
  sparkle: <path d="M12 2c0 6-4 10-10 10 6 0 10 4 10 10 0-6 4-10 10-10-6 0-10-4-10-10Z"/>,
  camera: <><path d="M5 6h3l2-3h4l2 3h3a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2Z"/><circle cx="12" cy="13" r="3.5"/></>,
  mic: <><rect x="9" y="2" width="6" height="13" rx="3"/><path d="M5 10v2a7 7 0 0 0 14 0v-2m-7 9v3m-4 0h8"/></>,
  sound: <path d="M3 9h4l5-4v14l-5-4H3Zm13 0a4 4 0 0 1 0 6m2-9a8 8 0 0 1 0 12"/>,
}

export type IconName = keyof typeof icons

interface IconProps { name: IconName; size?: number; className?: string }

export default function Icon({ name, size = 26, className }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" className={className}>
      {icons[name]}
    </svg>
  )
}
