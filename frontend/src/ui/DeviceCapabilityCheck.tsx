import { useState } from 'react'
import { useTranslation } from 'react-i18next'

type CheckState = 'idle' | 'checking' | 'passed' | 'failed'

function isIosInstalledPwa() {
  const ios = /iPad|iPhone|iPod/.test(navigator.userAgent)
  const standalone = window.matchMedia('(display-mode: standalone)').matches
  const iosStandalone = 'standalone' in navigator && Boolean((navigator as Navigator & { standalone?: boolean }).standalone)
  return ios && (standalone || iosStandalone)
}

export default function DeviceCapabilityCheck() {
  const { t } = useTranslation()
  const [camera, setCamera] = useState<CheckState>('idle')
  const [microphone, setMicrophone] = useState<CheckState>('idle')
  const [path, setPath] = useState<'unknown' | 'installed' | 'browser'>('unknown')

  async function check(kind: 'camera' | 'microphone') {
    const setState = kind === 'camera' ? setCamera : setMicrophone
    setState('checking')
    try {
      if (!navigator.mediaDevices?.getUserMedia) throw new Error('unsupported')
      const stream = await navigator.mediaDevices.getUserMedia({ [kind]: true, audio: kind === 'microphone' ? true : undefined, video: kind === 'camera' ? true : undefined })
      stream.getTracks().forEach((track) => track.stop())
      setState('passed')
      setPath(isIosInstalledPwa() ? 'installed' : 'browser')
    } catch {
      setState('failed')
    }
  }

  const status = (value: CheckState) => value === 'passed' ? t('checkPassed') : value === 'failed' ? t('checkFailed') : value === 'checking' ? t('checking') : t('notTested')

  return (
    <section className="device-check" aria-labelledby="device-check-title">
      <h2 id="device-check-title">{t('deviceCheckTitle')}</h2>
      <p>{t('deviceCheckHelp')}</p>
      <div className="device-actions">
        <button type="button" className="device-button" onClick={() => void check('camera')}>{t('testCamera')} <span>{status(camera)}</span></button>
        <button type="button" className="device-button" onClick={() => void check('microphone')}>{t('testMicrophone')} <span>{status(microphone)}</span></button>
      </div>
      {path !== 'unknown' && <p className="api-state">{path === 'installed' ? t('installedPath') : t('browserPath')}</p>}
    </section>
  )
}
