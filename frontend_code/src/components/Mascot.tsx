import { useState } from 'react'

/** 곰 캐릭터 다정이. 그림을 불러오지 못하면 표시하지 않습니다. */
export default function Mascot({ className = '' }: { className?: string }) {
  const [isUnavailable, setIsUnavailable] = useState(false)
  if (isUnavailable) return null
  return (
    <div className={`grid aspect-[9/7] w-full place-items-center ${className}`}>
      <img
        src={`${import.meta.env.BASE_URL}dajeongi-bear.webp`}
        alt="초록색 스카프를 하고 안내문을 든 곰 캐릭터 다정이"
        width={1130}
        height={1078}
        className="h-[92%] w-full min-h-0 object-contain"
        onError={() => setIsUnavailable(true)}
      />
    </div>
  )
}
