import { useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'

type Props = { modelUrl: string }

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
  const [activeScene, setActiveScene] = useState<HTMLElement>()

  async function start() {
    if (!host.current || starting || activeScene) return
    setStarting(true)
    try {
      if (!markerTargetUrl) {
        setStatus(t('arTargetMissing'))
        return
      }
      const target = await fetch(markerTargetUrl, { method: 'HEAD', cache: 'no-store' })
      if (!target.ok) {
        setStatus(t('arTargetMissing'))
        return
      }
      await loadScript(aframeUrl)
      await loadScript(mindArUrl)
      if (!window.AFRAME) throw new Error('A-Frame did not initialize')

      const scene = document.createElement('a-scene')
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
      const system = window.AFRAME.scenes?.at(-1)?.systems['mindar-image-system']
      if (!system?.start) throw new Error('Marker tracking is not available')
      await system.start()
      setStatus(t('arCameraStarted'))
    } catch {
      host.current?.replaceChildren()
      setActiveScene(undefined)
      setStatus(t('arStartFailed'))
    } finally {
      setStarting(false)
    }
  }

  function stop() {
    const system = window.AFRAME?.scenes?.find((scene) => scene.systems['mindar-image-system'])?.systems['mindar-image-system']
    system?.stop?.()
    host.current?.replaceChildren()
    setActiveScene(undefined)
    setStatus(t('arStopped'))
  }

  return (
    <section className="marker-ar" aria-label={t('markerArTitle')}>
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
