import { createElement, useRef, useState } from 'react'
import '@google/model-viewer'

type Props = { modelUrl: string; poster: string; alt: string }

export default function ModelViewerPanel({ modelUrl, poster, alt }: Props) {
  const viewer = useRef<HTMLElement>(null)
  const [failed, setFailed] = useState(false)

  function zoom(direction: 'in' | 'out') {
    const element = viewer.current as (HTMLElement & { fieldOfView?: string }) | null
    if (!element) return
    element.fieldOfView = direction === 'in' ? '25deg' : '45deg'
  }

  if (failed) {
    return (
      <div className="model-fallback">
        <img src={poster} alt={alt} />
        <p>3D model unavailable. Showing the 2D dish poster.</p>
      </div>
    )
  }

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
      <div className="model-controls" aria-label="3D model controls">
        <button type="button" onClick={() => zoom('out')}>−</button>
        <span>Drag to rotate</span>
        <button type="button" onClick={() => zoom('in')}>+</button>
      </div>
    </div>
  )
}
