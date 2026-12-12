import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { watchMarker } from './markerWatch'

type Props = { modelUrl: string }
type ArScene = HTMLElement & { systems?: Record<string, { start?: () => Promise<void> | void; stop?: () => void }> }

function releaseScene(scene: ArScene | undefined) {
  if (!scene) return
  try {
    scene.systems?.['mindar-image-system']?.stop?.()
  } catch {
    // MindAR can have a partially initialized controller after permission denial.
    scene.parentElement?.querySelectorAll('video').forEach(video => {
      if (video.srcObject instanceof MediaStream) video.srcObject.getTracks().forEach(track => track.stop())
    })
  }
  scene?.remove()
}

declare global {
  interface Window {
    AFRAME?: { scenes?: Array<{ systems: Record<string, { start?: () => Promise<void> | void; stop?: () => void }> }> }
  }
}

const aframeUrl = 'https://aframe.io/releases/1.5.0/aframe.min.js'
const mindArUrl = 'https://cdn.jsdelivr.net/npm/mind-ar@1.2.5/dist/mindar-image-aframe.prod.js'
const markerTargetUrl = import.meta.env.VITE_AR_MARKER_TARGET_URL?.trim()
const markerCardUrl = import.meta.env.VITE_AR_MARKER_CARD_URL?.trim()

function loadScript(src: string) {
  const existing = document.querySelector<HTMLScriptElement>(`script[src="${src}"]`)
  if (existing?.dataset.loaded === 'true') return Promise.resolve()
  return new Promise<void>((resolve, reject) => {
    const script = existing ?? document.createElement('script')
    script.src = src
    script.async = true
    script.onload = () => { script.dataset.loaded = 'true'; resolve() }
    script.onerror = () => reject(new Error('AR library could not be loaded'))
    if (!existing) document.head.append(script)
  })
}

export default function MarkerArViewer({ modelUrl }: Props) {
  const { t } = useTranslation()
  const host = useRef<HTMLDivElement>(null)
  const [status, setStatus] = useState('')
  const [starting, setStarting] = useState(false)
  const [activeScene, setActiveScene] = useState<ArScene>()
  const ownedScene = useRef<ArScene | undefined>(undefined)
  const attempt = useRef(0)
  const detach = useRef<() => void>(() => {})

  useEffect(() => () => {
    attempt.current++
    detach.current()
    releaseScene(ownedScene.current)
    ownedScene.current = undefined
  }, [])

  async function start() {
    if (!host.current || starting || activeScene) return
    setStarting(true)
    const id = ++attempt.current
    try {
      if (!markerTargetUrl) {
        setStatus(t('arTargetMissing'))
        return
      }
      const target = await fetch(markerTargetUrl, { method: 'HEAD', cache: 'no-store' })
      if (id !== attempt.current) return
      if (!target.ok) {
        setStatus(t('arTargetMissing'))
        return
      }
      await loadScript(aframeUrl)
      await loadScript(mindArUrl)
      if (id !== attempt.current) return
      if (!window.AFRAME) throw new Error('A-Frame did not initialize')

      const scene = document.createElement('a-scene') as ArScene
      ownedScene.current = scene
      scene.setAttribute('embedded', '')
      scene.setAttribute('vr-mode-ui', 'enabled: false')
      scene.setAttribute('device-orientation-permission-ui', 'enabled: false')
      scene.setAttribute('mindar-image', `imageTargetSrc: ${markerTargetUrl}; autoStart: false; uiScanning: false; uiLoading: false; maxTrack: 1`)
      scene.style.width = '100%'
      scene.style.height = '55vh'
      scene.style.minHeight = '320px'

      const assets = document.createElement('a-assets')
      const model = document.createElement('a-asset-item')
      model.id = 'zaad-dish-model'
      model.setAttribute('src', modelUrl)
      assets.append(model)

      const camera = document.createElement('a-camera')
      camera.setAttribute('position', '0 0 0')
      camera.setAttribute('look-controls', 'enabled: false')
      const anchor = document.createElement('a-entity')
      anchor.setAttribute('mindar-image-target', 'targetIndex: 0')
      const dishModel = document.createElement('a-gltf-model')
      dishModel.setAttribute('src', '#zaad-dish-model')
      dishModel.setAttribute('position', '0 0 0')
      dishModel.setAttribute('rotation', '0 0 0')
      dishModel.setAttribute('scale', '0.25 0.25 0.25')
      anchor.append(dishModel)
      scene.append(assets, camera, anchor)

      const loaded = new Promise<void>((resolve, reject) => {
        const timer = window.setTimeout(() => reject(new Error('AR scene startup timed out')), 15000)
        scene.addEventListener('loaded', () => { window.clearTimeout(timer); resolve() }, { once: true })
      })
      host.current.replaceChildren(scene)
      setActiveScene(scene)
      await loaded
      if (id !== attempt.current) { releaseScene(scene); return }
      const system = scene.systems?.['mindar-image-system']
      if (!system?.start) throw new Error('Marker tracking is not available')
      detach.current = watchMarker(scene, anchor, event => {
        if (id !== attempt.current) return
        if (event === 'arMarkerTimeout' || event === 'arStartFailed') stop()
        setStatus(t(event))
      })
      await system.start()
      if (id !== attempt.current) { releaseScene(scene); return }
    } catch {
      if (id !== attempt.current) return
      detach.current()
      releaseScene(ownedScene.current)
      ownedScene.current = undefined
      host.current?.replaceChildren()
      setActiveScene(undefined)
      setStatus(t('arStartFailed'))
    } finally {
      if (id === attempt.current) setStarting(false)
    }
  }

  function stop() {
    attempt.current++
    detach.current()
    releaseScene(ownedScene.current)
    ownedScene.current = undefined
    setStarting(false)
    host.current?.replaceChildren()
    setActiveScene(undefined)
    setStatus(t('arStopped'))
  }

  return (
    <section className="marker-ar" aria-label={t('markerArTitle')}>
      <p>{t('design.arHelp')}</p>
      <div className="marker-ar-actions">
        <button type="button" className="device-button" disabled={starting || Boolean(activeScene)} onClick={() => void start()}>
          {starting ? t('arStarting') : t('startMarkerAr')}
        </button>
        {activeScene && <button type="button" className="device-button" onClick={stop}>{t('stopMarkerAr')}</button>}
        {markerCardUrl && <a href={markerCardUrl} target="_blank" rel="noreferrer">{t('printMarkerCard')}</a>}
      </div>
      {status && <p role="status" className="api-state">{status}</p>}
      <div ref={host} className="marker-ar-stage" />
    </section>
  )
}
