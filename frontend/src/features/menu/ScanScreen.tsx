import { useEffect, useRef, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router'
import { useTranslation } from 'react-i18next'
import Button from '../../ui/Button'
import InputField from '../../ui/InputField'
import Icon from '../../ui/Icon'
import { icons } from '../../ui/icons'
import { TopBar } from '../../ui/Controls'
import { useApp } from '../../app/AppState'
import { dishIdFromCode } from '../../lib/format'

type CameraState = 'idle' | 'starting' | 'live' | 'blocked' | 'unsupported'

type Detector = { detect: (source: HTMLVideoElement) => Promise<{ rawValue: string }[]> }

/** 09 Scan — camera starts only on tap; manual dish code always works. */
export default function ScanScreen() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const { menu } = useApp()
  const [camera, setCamera] = useState<CameraState>('idle')
  const [code, setCode] = useState('')
  const [error, setError] = useState<string>()
  const video = useRef<HTMLVideoElement>(null)
  const stream = useRef<MediaStream | null>(null)

  const stop = () => { stream.current?.getTracks().forEach((track) => track.stop()); stream.current = null }
  useEffect(() => stop, [])

  const open = (raw: string) => {
    const id = dishIdFromCode(raw)
    if (menu.some((d) => d.id === id)) { stop(); navigate(`/dish/${id}`) }
    else setError(t('scan.notFound'))
  }

  const enable = async () => {
    if (!navigator.mediaDevices?.getUserMedia) { setCamera('unsupported'); return }
    setCamera('starting')
    try {
      const s = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' } })
      stream.current = s
      setCamera('live')
      if (video.current) { video.current.srcObject = s; await video.current.play() }
      const Ctor = (window as unknown as { BarcodeDetector?: new (o: { formats: string[] }) => Detector }).BarcodeDetector
      if (!Ctor) return
      const detector = new Ctor({ formats: ['qr_code'] })
      const tick = async () => {
        if (!stream.current || !video.current) return
        const found = await detector.detect(video.current).catch(() => [])
        if (found[0]) open(found[0].rawValue)
        else requestAnimationFrame(tick)
      }
      requestAnimationFrame(tick)
    } catch {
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
      {camera !== 'live' && <Button block onClick={enable} disabled={camera === 'starting'}>{t('scan.enable')}</Button>}
      {camera === 'live' && <p className="t-body-sm text-secondary text-center" role="status">{t('scan.looking')}</p>}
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
    </div>
  )
}
