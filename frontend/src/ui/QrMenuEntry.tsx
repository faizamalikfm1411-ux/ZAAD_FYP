import { useCallback, useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import QRCode from 'qrcode'

type Props = { onMenuOpen: (tableCode: string) => void }

export default function QrMenuEntry({ onMenuOpen }: Props) {
  const { t } = useTranslation()
  const [code, setCode] = useState('')
  const [status, setStatus] = useState<'idle' | 'scanning' | 'error'>('idle')
  const [qrImage, setQrImage] = useState('')
  const video = useRef<HTMLVideoElement>(null)
  const streamRef = useRef<MediaStream | null>(null)
  const scanId = useRef(0)

  const releaseCamera = useCallback(() => {
    scanId.current++
    streamRef.current?.getTracks().forEach(track => track.stop())
    streamRef.current = null
    if (video.current) video.current.srcObject = null
  }, [])

  useEffect(() => {
    let active = true
    void QRCode.toDataURL('ZAAD-TABLE-01', { width: 220, margin: 2 }).then((image) => { if (active) setQrImage(image) })
    return () => {
      active = false
      releaseCamera()
    }
  }, [releaseCamera])

  function cancelScan() {
    releaseCamera()
    setStatus('idle')
  }

  function submitCode(event: React.FormEvent) {
    event.preventDefault()
    if (code.trim().toUpperCase() === 'ZAAD-TABLE-01') {
      cancelScan()
      onMenuOpen(code.trim().toUpperCase())
    } else setStatus('error')
  }

  async function scanQr() {
    if (status === 'scanning') return
    const id = ++scanId.current
    setStatus('scanning')
    let stream: MediaStream | undefined
    try {
      if (!('BarcodeDetector' in window)) throw new Error('QR detection is unavailable')
      stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: 'environment' } } })
      if (id !== scanId.current) return
      streamRef.current = stream
      if (!video.current) {
        setStatus('idle')
        return
      }
      video.current.srcObject = stream
      await video.current.play()
      const Detector = (window as Window & { BarcodeDetector: new (options?: { formats: string[] }) => { detect: (source: HTMLVideoElement) => Promise<Array<{ rawValue: string }>> } }).BarcodeDetector
      const detector = new Detector({ formats: ['qr_code'] })
      const deadline = Date.now() + 15000
      while (id === scanId.current && Date.now() < deadline && video.current) {
        const result = await detector.detect(video.current)
        if (id !== scanId.current) return
        if (result.some((item) => item.rawValue.trim().toUpperCase() === 'ZAAD-TABLE-01')) {
          cancelScan()
          onMenuOpen('ZAAD-TABLE-01')
          return
        }
        await new Promise((resolve) => window.setTimeout(resolve, 180))
      }
      if (id === scanId.current) setStatus('error')
    } catch {
      if (id === scanId.current) setStatus('error')
    } finally {
      if (id === scanId.current) releaseCamera()
      else stream?.getTracks().forEach(track => track.stop())
    }
  }

  return (
    <section className="qr-entry" aria-labelledby="qr-entry-title">
      <h2 id="qr-entry-title">{t('qrEntryTitle')}</h2><p>{t('qrEntryHelp')}</p>
      {qrImage && <img className="table-qr" src={qrImage} alt={t('tableQrAlt')} />}
      <p className="qr-code-label" dir="ltr">ZAAD-TABLE-01</p>
      <button type="button" className="device-button" disabled={status === 'scanning'} onClick={() => void scanQr()}>{status === 'scanning' ? t('scanning') : t('scanQr')}</button>
      <video ref={video} className="qr-video" hidden={status !== 'scanning'} muted playsInline aria-label={t('design.scanHelp')} />
      {status === 'scanning' && <div className="scan-controls"><p role="status">{t('design.scanHelp')}</p><button className="secondary-button" onClick={cancelScan}>{t('design.cancelScan')}</button></div>}
      <form className="manual-code" onSubmit={submitCode}><label htmlFor="table-code">{t('manualCode')}</label><input id="table-code" value={code} onChange={(event) => setCode(event.target.value)} placeholder="ZAAD-TABLE-01" dir="ltr" autoCapitalize="characters" autoComplete="off" /><button type="submit">{t('openMenu')}</button></form>
      {status === 'error' && <p className="api-state error" role="alert">{t('invalidTableCode')}</p>}
    </section>
  )
}
