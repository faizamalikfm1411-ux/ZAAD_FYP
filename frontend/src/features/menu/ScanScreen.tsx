import { useEffect, useRef, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router'
import { useTranslation } from 'react-i18next'
import jsQR from 'jsqr'
import QRCode from 'qrcode'
import Button from '../../ui/Button'
import InputField from '../../ui/InputField'
import Icon from '../../ui/Icon'
import { icons } from '../../ui/icons'
import { TopBar } from '../../ui/Controls'
import { useApp } from '../../app/AppState'
import { dishIdFromCode } from '../../lib/format'

type CameraState = 'idle' | 'starting' | 'live' | 'blocked' | 'unsupported'

type Detector = { detect: (source: HTMLVideoElement) => Promise<{ rawValue: string }[]> }

const markerCardUrl =
  import.meta.env.VITE_AR_MARKER_CARD_URL?.trim() ||
  'https://faizamalikfm1411-ux.github.io/zaad-assets/models/markers/s2-sa-04-v2-print.pdf'

const QR_PRESETS = [
  { id: 'table', labelKey: 'scan.qrTable', value: 'ZAAD-TABLE-01' },
  { id: 'burger', labelKey: 'scan.qrBurger', value: 'classic-cheese-burger' },
  { id: 'pizza', labelKey: 'scan.qrPizza', value: 'pepperoni-pizza' },
] as const

/**
 * 09 Scan — camera starts only on tap (NFR-SEC-02).
 * Uses native BarcodeDetector when available and falls back to jsQR on an offscreen canvas
 * so QR scanning works across Windows Chrome/Edge, Firefox, Android Chrome, and iOS Safari.
 */
export default function ScanScreen() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const { menu } = useApp()
  const [camera, setCamera] = useState<CameraState>('idle')
  const [code, setCode] = useState('')
  const [error, setError] = useState<string>()
  const [preset, setPreset] = useState<(typeof QR_PRESETS)[number]['id']>('burger')
  const [qrDataUrl, setQrDataUrl] = useState<string>('')

  const video = useRef<HTMLVideoElement>(null)
  const canvas = useRef<HTMLCanvasElement | null>(null)
  const stream = useRef<MediaStream | null>(null)
  const scanTimer = useRef<number | null>(null)

  const activePreset = QR_PRESETS.find((p) => p.id === preset) ?? QR_PRESETS[0]

  useEffect(() => {
    let active = true
    const payload = activePreset.value
    QRCode.toDataURL(payload, { width: 320, margin: 2, color: { dark: '#141414', light: '#ffffff' } })
      .then((url) => { if (active) setQrDataUrl(url) })
      .catch(() => { if (active) setQrDataUrl('') })
    return () => { active = false }
  }, [activePreset.value])

  const stop = () => {
    if (scanTimer.current !== null) {
      window.clearInterval(scanTimer.current)
      scanTimer.current = null
    }
    stream.current?.getTracks().forEach((track) => track.stop())
    stream.current = null
    if (video.current) video.current.srcObject = null
  }
  useEffect(() => stop, [])

  const open = (raw: string) => {
    const trimmed = raw.trim()
    // Accept table QR codes (e.g. ZAAD-TABLE-01 or https://zaad.app/m?t=01) -> open Home menu.
    if (/^zaad-table-\d+$/i.test(trimmed) || /[?&]t=\d+/i.test(trimmed)) {
      stop()
      navigate('/home')
      return
    }
    const id = dishIdFromCode(trimmed)
    if (menu.some((d) => d.id === id)) {
      stop()
      navigate(`/dish/${id}`)
    } else {
      setError(t('scan.notFound'))
    }
  }

  const enable = async () => {
    if (!navigator.mediaDevices?.getUserMedia) { setCamera('unsupported'); return }
    setError(undefined)
    setCamera('starting')
    try {
      const s = await navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: 'environment' } } })
      stream.current = s
      setCamera('live')
      if (video.current) {
        video.current.srcObject = s
        await video.current.play()
      }

      const Ctor = (window as unknown as { BarcodeDetector?: new (o: { formats: string[] }) => Detector }).BarcodeDetector
      const detector = Ctor ? new Ctor({ formats: ['qr_code'] }) : null
      if (!canvas.current) canvas.current = document.createElement('canvas')

      scanTimer.current = window.setInterval(async () => {
        const el = video.current
        if (!stream.current || !el || el.readyState < 2 || el.videoWidth === 0) return

        // 1) Try native BarcodeDetector first when supported (Android Chrome).
        if (detector) {
          const found = await detector.detect(el).catch(() => [])
          if (found[0]?.rawValue) {
            open(found[0].rawValue)
            return
          }
        }

        // 2) Cross-browser fallback via jsQR (Windows Chrome/Edge, Firefox, iOS Safari).
        const c = canvas.current
        if (!c) return
        c.width = el.videoWidth
        c.height = el.videoHeight
        const ctx = c.getContext('2d', { willReadFrequently: true })
        if (!ctx) return
        ctx.drawImage(el, 0, 0, c.width, c.height)
        const frame = ctx.getImageData(0, 0, c.width, c.height)
        const decoded = jsQR(frame.data, frame.width, frame.height, { inversionAttempts: 'dontInvert' })
        if (decoded?.data) {
          open(decoded.data)
        }
      }, 220)
    } catch {
      stop()
      setCamera('blocked')
    }
  }

  const submit = (e: FormEvent) => { e.preventDefault(); if (code.trim()) open(code) }

  return (
    <div className="screen-pad stack-4">
      <TopBar title={t('scan.title')} to="/home" />
      <p className="t-body text-secondary">{t('scan.body')}</p>
      <div className="viewfinder">
        <video ref={video} className={camera === 'live' ? 'is-live' : ''} playsInline muted />
        <span className="viewfinder-frame" />
        {camera !== 'live' && <Icon src={icons.scanFrame} size={48} mode="original" className="viewfinder-icon" />}
      </div>
      {camera !== 'live' ? (
        <Button block onClick={enable} disabled={camera === 'starting'}>{t('scan.enable')}</Button>
      ) : (
        <div className="stack-2">
          <p className="t-body-sm text-secondary text-center" role="status">{t('scan.looking')}</p>
          <Button block variant="secondary" onClick={() => { stop(); setCamera('idle') }}>{t('ar.stopCamera')}</Button>
        </div>
      )}
      {(camera === 'blocked' || camera === 'unsupported') && (
        <div className="note-warning" role="alert">
          <Icon src={icons.info} size={20} />
          <p className="t-body-sm">{camera === 'blocked' ? t('scan.blocked') : t('scan.unsupported')}</p>
        </div>
      )}
      <form className="code-row" onSubmit={submit}>
        <InputField label={t('scan.code')} placeholder={t('scan.codePlaceholder')} value={code} onChange={(e) => { setCode(e.target.value); setError(undefined) }} error={error} autoCapitalize="none" />
        <Button type="submit" variant="secondary">{t('scan.open')}</Button>
      </form>

      <section className="card stack-3 qr-demo-card">
        <div className="stack-1">
          <h2 className="t-h4">{t('scan.qrCardTitle')}</h2>
          <p className="t-body-sm text-secondary">{t('scan.qrCardBody')}</p>
        </div>
        <div className="chip-wrap">
          {QR_PRESETS.map((item) => (
            <button
              key={item.id}
              type="button"
              className={`ar-ing-chip t-label-sm ${preset === item.id ? 'is-selected' : ''}`}
              aria-pressed={preset === item.id}
              onClick={() => setPreset(item.id)}
            >
              {t(item.labelKey)}
            </button>
          ))}
        </div>
        {qrDataUrl && (
          <div className="qr-preview-box">
            <img src={qrDataUrl} alt={activePreset.value} className="qr-preview-img" />
            <code className="t-caption text-secondary">{activePreset.value}</code>
          </div>
        )}
        <div className="row-gap">
          <Button variant="secondary" className="grow" onClick={() => open(activePreset.value)}>{t('scan.testOpen')}</Button>
          <a className="btn btn-dark grow" href={markerCardUrl} target="_blank" rel="noreferrer" style={{ textDecoration: 'none' }}>
            {t('ar.printMarkerCard')}
          </a>
        </div>
      </section>
    </div>
  )
}
