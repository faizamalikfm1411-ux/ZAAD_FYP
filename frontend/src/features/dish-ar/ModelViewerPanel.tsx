import { createElement, useRef, useState } from 'react'
import { useEffect } from 'react'
import { useTranslation } from 'react-i18next'

let modelViewerRegistration: Promise<unknown> | undefined

type Props = { modelUrl: string; poster: string; alt: string }

export default function ModelViewerPanel({ modelUrl, poster, alt }: Props) {
  const { t } = useTranslation()
  const viewer = useRef<HTMLElement>(null)
  const [failed, setFailed] = useState(false)
  const [registered, setRegistered] = useState(false)

  useEffect(() => {
    let active = true
    modelViewerRegistration ??= import('@google/model-viewer')
    modelViewerRegistration.then(() => {
      if (active) setRegistered(true)
    }).catch(() => {
      if (active) setFailed(true)
    })
    return () => { active = false }
  }, [])

  function zoom(direction: 'in' | 'out') {
    const element = viewer.current as (HTMLElement & { fieldOfView?: string }) | null
    if (!element) return
    element.fieldOfView = direction === 'in' ? '25deg' : '45deg'
  }

  if (failed) {
    return (
      <div className="model-fallback">
        <img src={poster} alt={alt} />
        <p>{t('design.modelFallback')}</p>
      </div>
    )
  }

  if (!registered) return <div className="model-viewer-loading" role="status">{t('loadingViewer')}</div>

  return (
    <div className="model-viewer-panel">
      {createElement('model-viewer', {
        ref: viewer,
        src: modelUrl,
        poster,
        alt,
        'camera-controls': true,
        'auto-rotate': true,
        exposure: '1',
        onError: () => setFailed(true),
      })}
      <div className="model-controls" aria-label={t('design.modelControls')}>
        <button type="button" aria-label={t('design.zoomOut')} onClick={() => zoom('out')}>−</button>
        <span>{t('design.dragRotate')}</span>
        <button type="button" aria-label={t('design.zoomIn')} onClick={() => zoom('in')}>+</button>
      </div>
    </div>
  )
}
