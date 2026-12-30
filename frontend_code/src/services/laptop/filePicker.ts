/** 파일을 고르는 창을 엽니다. 고르지 않고 닫으면 null을 반환합니다. */
export function pickFile(accept: string) {
  return new Promise<File | null>(resolve => {
    const input = document.createElement('input')
    input.type = 'file'
    input.accept = accept
    input.addEventListener('change', () => resolve(input.files?.[0] ?? null))
    input.addEventListener('cancel', () => resolve(null))
    input.click()
  })
}
