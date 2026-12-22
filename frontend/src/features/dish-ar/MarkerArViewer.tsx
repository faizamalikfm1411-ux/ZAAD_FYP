import { useEffect, useRef, useState, type PointerEvent, type TouchEvent, type WheelEvent } from 'react'
import { useTranslation } from 'react-i18next'
import Button from '../../ui/Button'
import { watchMarker } from './markerWatch'

const DEFAULT_MARKER_TARGET_URL =
  'https://faizamalikfm1411-ux.github.io/zaad-assets/models/markers/s2-sa-04-v2.mind'
const DEFAULT_MARKER_CARD_URL =
  'https://faizamalikfm1411-ux.github.io/zaad-assets/models/markers/s2-sa-04-v2-print.pdf'

const AFRAME_URL = 'https://aframe.io/releases/1.5.0/aframe.min.js'
const MINDAR_URL = 'https://cdn.jsdelivr.net/npm/mind-ar@1.2.5/dist/mindar-image-aframe.prod.js'

const markerTargetUrl = import.meta.env.VITE_AR_MARKER_TARGET_URL?.trim() || DEFAULT_MARKER_TARGET_URL
const markerCardUrl = import.meta.env.VITE_AR_MARKER_CARD_URL?.trim() || DEFAULT_MARKER_CARD_URL

type ArScene = HTMLElement & {
  systems?: Record<string, { start?: () => Promise<void> | void; stop?: () => void }>
}

type ThreeVector3 = { x: number; y: number; z: number }
type ThreeBox3 = {
  setFromObject: (obj: unknown) => ThreeBox3
  getSize: (target: ThreeVector3) => ThreeVector3
  getCenter: (target: ThreeVector3) => ThreeVector3
  min: ThreeVector3
}
type ThreeNS = {
  Box3: new () => ThreeBox3
  Vector3: new () => ThreeVector3
}

declare global {
  interface Window {
    THREE?: ThreeNS
    AFRAME?: {
      components?: Record<string, unknown>
      registerComponent?: (name: string, def: Record<string, unknown>) => void
      scenes?: Array<{ systems: Record<string, { start?: () => Promise<void> | void; stop?: () => void }> }>
    }
  }
}

export type MarkerArPhase = 'idle' | 'starting' | 'searching' | 'tracking' | 'timeout' | 'https-required' | 'error'

type Props = {
  modelUrl: string
  dishName: string
  onFallbackToMode1: (reason?: string) => void
  onPhaseChange?: (phase: MarkerArPhase) => void
}

function loadScript(src: string): Promise<void> {
  const existing = document.querySelector<HTMLScriptElement>(`script[src="${src}"]`)
  if (existing?.dataset.loaded === 'true') return Promise.resolve()
  return new Promise<void>((resolve, reject) => {
    const script = existing ?? document.createElement('script')
    script.src = src
    script.async = true
    const onLoad = () => {
      script.dataset.loaded = 'true'
      resolve()
    }
    const onError = () => reject(new Error(`Could not load ${src}`))
    script.addEventListener('load', onLoad, { once: true })
    script.addEventListener('error', onError, { once: true })
    if (!existing) document.head.append(script)
  })
}

/**
 * Registers an A-Frame component that normalizes any loaded GLB dish model so it sits
 * flat on top of the printed table marker card at realistic table scale (~0.85 of A6 width).
 */
function ensureTableDishComponent() {
  const AFRAME = window.AFRAME
  if (!AFRAME?.registerComponent || AFRAME.components?.['zaad-table-dish']) return
  AFRAME.registerComponent('zaad-table-dish', {
    schema: { targetSize: { type: 'number', default: 0.85 } },
    init: function (this: { el: HTMLElement; data: { targetSize: number } }) {
      this.el.addEventListener('model-loaded', (event: Event) => {
        const THREE = window.THREE
        const model = (event as CustomEvent<{ model?: { position: ThreeVector3; scale: { setScalar: (n: number) => void } } }>).detail?.model
        if (!THREE || !model) return
        const box = new THREE.Box3().setFromObject(model)
        const size = box.getSize(new THREE.Vector3())
        const footprint = Math.max(size.x, size.z, size.y, 0.001)
        const scale = this.data.targetSize / footprint
        model.scale.setScalar(scale)
        const scaledBox = new THREE.Box3().setFromObject(model)
        const center = scaledBox.getCenter(new THREE.Vector3())
        // Center horizontally on the marker and place the bottom flush on the table surface (+0.02 lift avoids z-fighting).
        model.position.x -= center.x
        model.position.z -= center.z
        model.position.y -= scaledBox.min.y - 0.02
      })
    },
  })
}

function stopCameraStreams(root: ParentNode | null | undefined) {
  const scopes: ParentNode[] = [document]
  if (root && root !== document) scopes.unshift(root)
  for (const scope of scopes) {
    scope.querySelectorAll('video').forEach((video) => {
      const media = video.srcObject
      if (media instanceof MediaStream) {
        media.getTracks().forEach((track) => track.stop())
      }
      video.srcObject = null
      if (video.classList.contains('mindar-ui-video') || video.parentElement === document.body) {
        video.remove()
      }
    })
  }
}

function releaseScene(scene: ArScene | undefined, host: HTMLElement | null) {
  if (scene) {
    try {
      scene.systems?.['mindar-image-system']?.stop?.()
    } catch {
      // MindAR can leave a partially initialized controller after permission denial.
    }
    scene.remove()
  }
  stopCameraStreams(host)
  host?.replaceChildren()
  // Clean up any MindAR overlay nodes attached to body.
  document.querySelectorAll('.mindar-ui-overlay').forEach((node) => node.remove())
}

/**
 * Mode 2 — Genuine WebAR Marker-Anchored Viewer (MindAR.js + A-Frame/Three.js).
 * Opens the rear camera on explicit user tap, tracks the printed A6 ZAAD marker card,
 * and anchors the 3D dish upright on the real restaurant table with walk-around 6DoF
 * stability and touch rotate/pinch gestures (SRS FR-AR-03, FR-AR-04, FR-AR-05).
 */
export default function MarkerArViewer({ modelUrl, dishName, onFallbackToMode1, onPhaseChange }: Props) {
  const { t } = useTranslation()
  const host = useRef<HTMLDivElement>(null)
  const ownedScene = useRef<ArScene | undefined>(undefined)
  const dishPivotRef = useRef<HTMLElement | null>(null)
  const detachWatch = useRef<() => void>(() => {})
  const attempt = useRef(0)

  const [phase, setPhase] = useState<MarkerArPhase>('idle')
  const [statusMessage, setStatusMessage] = useState('')
  const [yawDeg, setYawDeg] = useState(0)
  const [userScale, setUserScale] = useState(1)

  const gesture = useRef<{ lastX?: number; lastDist?: number; mouseDragging?: boolean }>({})

  function updatePhase(next: MarkerArPhase, message: string) {
    setPhase(next)
    setStatusMessage(message)
    onPhaseChange?.(next)
  }

  // Apply interactive rotate (one-finger drag) and zoom (two-finger pinch) to the anchored dish.
  useEffect(() => {
    const pivot = dishPivotRef.current
    if (!pivot) return
    // Parent anchor rotates +90deg on X so the Y-up GLB sits upright on the flat table card.
    pivot.setAttribute('rotation', `90 ${yawDeg.toFixed(1)} 0`)
    pivot.setAttribute('scale', `${userScale.toFixed(3)} ${userScale.toFixed(3)} ${userScale.toFixed(3)}`)
  }, [yawDeg, userScale])

  useEffect(() => () => {
    attempt.current++
    detachWatch.current()
    releaseScene(ownedScene.current, host.current)
    ownedScene.current = undefined
    dishPivotRef.current = null
  }, [])

  async function startCameraAr() {
    if (!host.current || phase === 'starting' || phase === 'searching' || phase === 'tracking') return
    const id = ++attempt.current

    if (!modelUrl) {
      updatePhase('error', t('ar.fallback'))
      return
    }

    // Mobile Safari & Chrome block getUserMedia on plain HTTP LAN origins (except localhost).
    if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia) {
      updatePhase('https-required', t('ar.httpsRequired'))
      return
    }

    updatePhase('starting', t('ar.startingCamera'))
    try {
      const head = await fetch(markerTargetUrl, { method: 'HEAD', cache: 'no-store' })
      if (id !== attempt.current) return
      if (!head.ok) {
        updatePhase('error', t('ar.targetMissing'))
        return
      }

      await loadScript(AFRAME_URL)
      await loadScript(MINDAR_URL)
      if (id !== attempt.current) return
      if (!window.AFRAME) throw new Error('A-Frame did not initialize')
      ensureTableDishComponent()

      const scene = document.createElement('a-scene') as ArScene
      ownedScene.current = scene
      scene.setAttribute('embedded', '')
      scene.setAttribute('color-space', 'sRGB')
      scene.setAttribute('renderer', 'colorManagement: true; physicallyCorrectLights: true; antialias: true; alpha: true')
      scene.setAttribute('vr-mode-ui', 'enabled: false')
      scene.setAttribute('device-orientation-permission-ui', 'enabled: false')
      // OneEuro smoothing reduces drift/jitter while walking around the marker card (SRS NFR-PERF-05).
      scene.setAttribute(
        'mindar-image',
        `imageTargetSrc: ${markerTargetUrl}; autoStart: false; uiScanning: false; uiLoading: false; maxTrack: 1; filterMinCF: 0.001; filterBeta: 0.01; missTolerance: 8; warmupTolerance: 3`,
      )
      scene.className = 'ar-mindar-scene'

      const assets = document.createElement('a-assets')
      const assetItem = document.createElement('a-asset-item')
      assetItem.id = 'zaad-dish-glb'
      assetItem.setAttribute('src', modelUrl)
      assetItem.setAttribute('crossorigin', 'anonymous')
      assets.append(assetItem)

      // Three-point lighting so PBR food materials look natural on a real table.
      const ambient = document.createElement('a-entity')
      ambient.setAttribute('light', 'type: ambient; color: #ffffff; intensity: 0.85')
      const hemi = document.createElement('a-entity')
      hemi.setAttribute('light', 'type: hemisphere; color: #fff8eb; groundColor: #4a4035; intensity: 0.75')
      const keyLight = document.createElement('a-entity')
      keyLight.setAttribute('light', 'type: directional; color: #ffffff; intensity: 1.15')
      keyLight.setAttribute('position', '1 2 2')

      const camera = document.createElement('a-camera')
      camera.setAttribute('position', '0 0 0')
      camera.setAttribute('look-controls', 'enabled: false')

      const anchor = document.createElement('a-entity')
      anchor.setAttribute('mindar-image-target', 'targetIndex: 0')

      // Pivot aligns the Y-up food model upright (+90 deg around X) on the flat printed marker card.
      const pivot = document.createElement('a-entity')
      pivot.setAttribute('position', '0 0 0')
      pivot.setAttribute('rotation', `90 ${yawDeg} 0`)
      pivot.setAttribute('scale', `${userScale} ${userScale} ${userScale}`)
      dishPivotRef.current = pivot

      const dishModel = document.createElement('a-gltf-model')
      dishModel.setAttribute('src', '#zaad-dish-glb')
      dishModel.setAttribute('zaad-table-dish', 'targetSize: 0.85')
      pivot.append(dishModel)
      anchor.append(pivot)

      scene.append(assets, ambient, hemi, keyLight, camera, anchor)

      const loaded = new Promise<void>((resolve, reject) => {
        const timer = window.setTimeout(() => reject(new Error('AR scene startup timed out')), 15000)
        scene.addEventListener('loaded', () => {
          window.clearTimeout(timer)
          resolve()
        }, { once: true })
      })

      host.current.replaceChildren(scene)
      await loaded
      if (id !== attempt.current) {
        releaseScene(scene, host.current)
        return
      }

      detachWatch.current()
      detachWatch.current = watchMarker(scene, anchor, (event) => {
        if (id !== attempt.current) return
        if (event === 'arCameraStarted') updatePhase('searching', t('ar.pointAtMarker'))
        else if (event === 'arTracking') updatePhase('tracking', t('ar.trackingActive', { name: dishName }))
        else if (event === 'arMarkerTimeout') updatePhase('timeout', t('ar.markerTimeout'))
        else {
          stopCameraAr(false)
          updatePhase('error', t('ar.startFailed'))
          onFallbackToMode1(t('ar.startFailed'))
        }
      })

      const system = scene.systems?.['mindar-image-system']
      if (!system?.start) throw new Error('MindAR tracking system unavailable')
      await system.start()
      if (id !== attempt.current) {
        releaseScene(scene, host.current)
        return
      }
      updatePhase('searching', t('ar.pointAtMarker'))
    } catch {
      if (id !== attempt.current) return
      detachWatch.current()
      releaseScene(ownedScene.current, host.current)
      ownedScene.current = undefined
      dishPivotRef.current = null
      updatePhase('error', t('ar.startFailed'))
      onFallbackToMode1(t('ar.startFailed'))
    }
  }

  function stopCameraAr(resetPhase = true) {
    attempt.current++
    detachWatch.current()
    releaseScene(ownedScene.current, host.current)
    ownedScene.current = undefined
    dishPivotRef.current = null
    if (resetPhase) updatePhase('idle', t('ar.stopped'))
  }

  function onTouchStart(e: TouchEvent<HTMLDivElement>) {
    if (e.touches.length === 1) {
      gesture.current = { lastX: e.touches[0].clientX }
    } else if (e.touches.length === 2) {
      const dx = e.touches[0].clientX - e.touches[1].clientX
      const dy = e.touches[0].clientY - e.touches[1].clientY
      gesture.current = { lastDist: Math.hypot(dx, dy) }
    }
  }

  function onTouchMove(e: TouchEvent<HTMLDivElement>) {
    if (phase !== 'tracking') return
    if (e.touches.length === 1 && gesture.current.lastX !== undefined) {
      const dx = e.touches[0].clientX - gesture.current.lastX
      gesture.current.lastX = e.touches[0].clientX
      setYawDeg((prev) => prev + dx * 0.6)
    } else if (e.touches.length === 2 && gesture.current.lastDist) {
      const dx = e.touches[0].clientX - e.touches[1].clientX
      const dy = e.touches[0].clientY - e.touches[1].clientY
      const dist = Math.hypot(dx, dy)
      const ratio = dist / gesture.current.lastDist
      gesture.current.lastDist = dist
      setUserScale((prev) => Math.min(2, Math.max(0.5, prev * ratio)))
    }
  }

  function onTouchEnd() {
    gesture.current = {}
  }

  function onPointerDown(e: PointerEvent<HTMLDivElement>) {
    if (e.pointerType !== 'mouse' || phase !== 'tracking') return
    gesture.current = { lastX: e.clientX, mouseDragging: true }
  }

  function onPointerMove(e: PointerEvent<HTMLDivElement>) {
    if (e.pointerType !== 'mouse' || !gesture.current.mouseDragging || phase !== 'tracking') return
    if (gesture.current.lastX !== undefined) {
      const dx = e.clientX - gesture.current.lastX
      gesture.current.lastX = e.clientX
      setYawDeg((prev) => prev + dx * 0.6)
    }
  }

  function onPointerUp(e: PointerEvent<HTMLDivElement>) {
    if (e.pointerType === 'mouse') gesture.current = {}
  }

  function onWheel(e: WheelEvent<HTMLDivElement>) {
    if (phase !== 'tracking') return
    const factor = e.deltaY < 0 ? 1.06 : 0.94
    setUserScale((prev) => Math.min(2, Math.max(0.5, prev * factor)))
  }

  const cameraActive = phase === 'starting' || phase === 'searching' || phase === 'tracking' || phase === 'timeout'

  return (
    <div
      className="ar-marker-stage"
      onTouchStart={onTouchStart}
      onTouchMove={onTouchMove}
      onTouchEnd={onTouchEnd}
      onPointerDown={onPointerDown}
      onPointerMove={onPointerMove}
      onPointerUp={onPointerUp}
      onPointerCancel={onPointerUp}
      onWheel={onWheel}
    >
      <div ref={host} className="ar-mindar-host" />

      {!cameraActive && (
        <div className="ar-marker-prompt">
          <div className="ar-marker-card stack-3">
            <p className="t-h4">{t('ar.mode2Title')}</p>
            <p className="t-body-sm text-secondary">
              {statusMessage || t('ar.mode2Intro')}
            </p>
            {modelUrl ? (
              <Button block onClick={() => void startCameraAr()}>{t('ar.startCamera')}</Button>
            ) : (
              <p className="t-body-sm text-secondary">{t('ar.fallback')}</p>
            )}
            <div className="ar-marker-links">
              <a className="link t-label" href={markerCardUrl} target="_blank" rel="noreferrer">
                {t('ar.printMarkerCard')}
              </a>
              <button type="button" className="link t-label ar-link-btn" onClick={() => onFallbackToMode1()}>
                {t('ar.switchToMode1')}
              </button>
            </div>
          </div>
        </div>
      )}

      {cameraActive && (
        <>
          {phase === 'searching' && <div className="ar-reticle" aria-hidden="true" />}
          <div className="ar-marker-hud" role="status">
            <span className={`ar-track-dot ${phase === 'tracking' ? 'is-live' : ''}`} aria-hidden="true" />
            <span className="t-label-sm">{statusMessage}</span>
            {phase === 'timeout' && (
              <button type="button" className="ar-hud-action t-label-sm" onClick={() => onFallbackToMode1()}>
                {t('ar.switchToMode1')}
              </button>
            )}
            <button type="button" className="ar-hud-action t-label-sm" onClick={() => stopCameraAr(true)}>
              {t('ar.stopCamera')}
            </button>
          </div>
        </>
      )}
    </div>
  )
}
