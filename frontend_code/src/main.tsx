import React from 'react'
import ReactDOM from 'react-dom/client'
import App, { AppLayout } from './App'
import { findPreview } from './dev/previewScreens'
import ScreenGallery, { galleryPath } from './ScreenGallery'
import './index.css'

const isGallery = window.location.pathname.replace(/\/+$/, '') === galleryPath
const preview = isGallery ? findPreview(new URLSearchParams(window.location.search).get('preview')) : undefined

/** 주소에 따라 실제 서비스, 화면 모아보기, 개별 미리보기 중 하나를 표시합니다. */
function getRootElement() {
  if (preview) return <div inert><AppLayout view={preview.view} showTestBadge onPress={() => {}}/></div>
  return isGallery ? <ScreenGallery/> : <App/>
}

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>{getRootElement()}</React.StrictMode>,
)
