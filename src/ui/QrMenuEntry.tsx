import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import QRCode from 'qrcode'

type Props = { onMenuOpen: (tableCode: string) => void }

export default function QrMenuEntry({ onMenuOpen }: Props) {
  const { t } = useTranslation()
  const [code, setCode] = useState('ZAAD-TABLE-01')
  const [status, setStatus] = useState<'idle' | 'scanning' | 'error'>('idle')
  const [qrImage, setQrImage] = useState('')
  const video = useRef<HTMLVideoElement>(null)

  useEffect(() => {
    void QRCode.toDataURL('ZAAD-TABLE-01', { width: 220, margin: 2 }).then(setQrImage)
  }, [])

  function submitCode(event: React.FormEvent) {
    event.preventDefault()
    if (code.trim().toUpperCase() === 'ZAAD-TABLE-01') {
      onMenuOpen(code.trim().toUpperCase())
      return
    }
    setStatus('error')
  }

  async function scanQr() {
    setStatus('scanning')
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: true })
      if (!('BarcodeDetector' in window)) {
        stream.getTracks().forEach((track) => track.stop())
        setStatus('error')
        return
      }
      if (video.current) {
        video.current.srcObject = stream
        await video.current.play()
      }
      const Detector = (window as Window & { BarcodeDetector: new (options?: { formats: string[] }) => { detect: (source: HTMLVideoElement) => Promise<Array<{ rawValue: string }>> } }).BarcodeDetector
      const result = await new Detector({ formats: ['qr_code'] }).detect(video.current!)
      const value = result[0]?.rawValue?.trim().toUpperCase()
      stream.getTracks().forEach((track) => track.stop())
      if (value === 'ZAAD-TABLE-01') onMenuOpen(value)
      else setStatus('error')
    } catch {
      setStatus('error')
    }
  }

  return (
    <section className="qr-entry" aria-labelledby="qr-entry-title">
      <h2 id="qr-entry-title">{t('qrEntryTitle')}</h2>
      <p>{t('qrEntryHelp')}</p>
      {qrImage && <img className="table-qr" src={qrImage} alt={t('tableQrAlt')} />}
      <p className="qr-code-label">ZAAD-TABLE-01</p>
      <button type="button" className="device-button" onClick={() => void scanQr()}>{t('scanQr')} <span>{status === 'scanning' ? t('scanning') : ''}</span></button>
      <form className="manual-code" onSubmit={submitCode}>
        <label htmlFor="table-code">{t('manualCode')}</label>
        <input id="table-code" value={code} onChange={(event) => setCode(event.target.value)} placeholder="ZAAD-TABLE-01" />
        <button type="submit">{t('openMenu')}</button>
      </form>
      {status === 'error' && <p className="api-state error" role="alert">{t('invalidTableCode')}</p>}
      <video ref={video} className="qr-video" muted playsInline aria-hidden="true" />
    </section>
  )
}
