import { useEffect, useState, type ReactNode } from 'react'
import { Link, useNavigate } from 'react-router'
import { useTranslation } from 'react-i18next'
import BottomSheet from '../../ui/BottomSheet'
import Button from '../../ui/Button'
import Icon from '../../ui/Icon'
import { icons } from '../../ui/icons'
import { Segmented, Toggle } from '../../ui/Controls'
import { useApp } from '../../app/AppState'

type Perm = 'granted' | 'denied' | 'prompt' | 'unknown'

function usePermission(name: 'camera' | 'microphone') {
  const [state, setState] = useState<Perm>('unknown')
  useEffect(() => {
    let status: PermissionStatus | undefined
    navigator.permissions?.query({ name: name as PermissionName })
      .then((s) => { status = s; setState(s.state); s.onchange = () => setState(s.state) })
      .catch(() => setState('unknown'))
    return () => { if (status) status.onchange = null }
  }, [name])
  return state
}

function Row({ icon, label, children, danger, onClick, to }: { icon: string; label: string; children?: ReactNode; danger?: boolean; onClick?: () => void; to?: string }) {
  const inner = (
    <>
      <span className={`row-icon ${danger ? 'is-danger' : ''}`}><Icon src={icon} size={20} /></span>
      <span className={`t-body-lg grow ${danger ? 'text-error' : ''}`}>{label}</span>
      {children}
    </>
  )
  if (to) return <Link to={to} className="settings-row">{inner}<Icon src={icons.chevronEnd} size={20} className="text-tertiary flip-rtl" /></Link>
  if (onClick) return <button type="button" className="settings-row" onClick={onClick}>{inner}</button>
  return <div className="settings-row">{inner}</div>
}

/** 13 Settings — theme, language, ARIA voice options, permissions, account. */
export default function SettingsScreen() {
  const { t, i18n } = useTranslation()
  const navigate = useNavigate()
  const { theme, setTheme, prefs, setPref, signOut, updateProfile } = useApp()
  const [logout, setLogout] = useState(false)
  const [disclaimer, setDisclaimer] = useState(false)
  const camera = usePermission('camera')
  const mic = usePermission('microphone')
  const dark = theme === 'dark' || (theme === 'system' && document.documentElement.dataset.theme === 'dark')
  const lang = i18n.language === 'ur' ? 'ur' : 'en'

  const permLabel = (p: Perm) => (
    <span className={`t-body ${p === 'denied' ? 'text-error' : 'text-secondary'}`}>{t(`settings.perm.${p}`)}</span>
  )

  return (
    <div className="screen-pad stack-3 settings">
      <h1 className="t-h1 title-row">{t('nav.settings')}</h1>

      <h2 className="t-overline text-secondary">{t('settings.appearance')}</h2>
      <div className="settings-group">
        <Row icon={icons.moon} label={t('settings.dark')}><Toggle checked={dark} onChange={(v) => setTheme(v ? 'dark' : 'light')} label={t('settings.dark')} /></Row>
      </div>

      <h2 className="t-overline text-secondary">{t('settings.language')}</h2>
      <Segmented
        label={t('settings.language')}
        value={lang}
        onChange={(v) => { void i18n.changeLanguage(v); void updateProfile({ language: v }).catch(() => undefined) }}
        options={[{ value: 'en', label: 'English', lang: 'en' }, { value: 'ur', label: 'اردو', lang: 'ur' }]}
      />

      <h2 className="t-overline text-secondary">ARIA</h2>
      <div className="settings-group">
        <Row icon={icons.volume} label={t('settings.voiceGuidance')}><Toggle checked={prefs.voiceGuidance} onChange={(v) => setPref('voiceGuidance', v)} label={t('settings.voiceGuidance')} /></Row>
        <Row icon={icons.mic} label={t('settings.voiceCommands')}><Toggle checked={prefs.voiceCommands} onChange={(v) => setPref('voiceCommands', v)} label={t('settings.voiceCommands')} /></Row>
        <Row icon={icons.sparkle} label={t('settings.proactive')}><Toggle checked={prefs.proactive} onChange={(v) => setPref('proactive', v)} label={t('settings.proactive')} /></Row>
      </div>

      <h2 className="t-overline text-secondary">{t('settings.permissions')}</h2>
      <div className="settings-group">
        <Row icon={icons.camera} label={t('settings.camera')} to="/scan">{permLabel(camera)}</Row>
        <Row icon={icons.mic} label={t('settings.microphone')} to="/aria">{permLabel(mic)}</Row>
      </div>

      <h2 className="t-overline text-secondary">{t('settings.account')}</h2>
      <div className="settings-group">
        <Row icon={icons.edit} label={t('auth.changeTitle')} to="/settings/password" />
        <Row icon={icons.info} label={t('settings.disclaimer')} onClick={() => setDisclaimer(true)}><Icon src={icons.chevronEnd} size={20} className="text-tertiary flip-rtl" /></Row>
        <Row icon={icons.logout} label={t('settings.logout')} danger onClick={() => setLogout(true)} />
      </div>

      <BottomSheet open={logout} onClose={() => setLogout(false)} labelledBy="logout-title" centered>
        <h2 id="logout-title" className="t-h2">{t('settings.logoutTitle')}</h2>
        <p className="t-body text-secondary">{t('settings.logoutBody')}</p>
        <Button block onClick={() => { signOut(); navigate('/signin', { replace: true }) }}>{t('settings.logoutYes')}</Button>
        <Button block variant="ghost" onClick={() => setLogout(false)}>{t('settings.logoutNo')}</Button>
      </BottomSheet>

      <BottomSheet open={disclaimer} onClose={() => setDisclaimer(false)} labelledBy="disclaimer-title">
        <h2 id="disclaimer-title" className="t-h2">{t('settings.disclaimer')}</h2>
        <p className="t-body text-secondary">{t('settings.disclaimerBody')}</p>
        <Button block onClick={() => setDisclaimer(false)}>{t('common.ok')}</Button>
      </BottomSheet>
    </div>
  )
}
