import { createElement, useEffect, useRef, useState } from 'react'
import { Navigate, useNavigate, useParams } from 'react-router'
import { useTranslation } from 'react-i18next'
import Button from '../../ui/Button'
import Icon from '../../ui/Icon'
import { icons } from '../../ui/icons'
import IntakeSheet from './IntakeSheet'
import { useApp, useUser } from '../../app/AppState'
import { dishName, formatPrice } from '../../lib/format'
import { getDishSafety } from '../../safety/dishSafety'
import { speak } from '../voice/useVoiceInput'

/**
 * 08 AR view. Shows the dish's 3D model (model-viewer, which offers "View in your space"
 * on supported phones). When the model can't load, the dish photo stands in on the
 * tracked plate, as in the Figma frame. DANGER dishes never open here.
 */
export default function ArViewScreen() {
  const { dishId } = useParams()
  const { t, i18n } = useTranslation()
  const navigate = useNavigate()
  const user = useUser()
  const { menu, menuStatus, prefs } = useApp()
  const [modelFailed, setModelFailed] = useState(false)
  const [sheet, setSheet] = useState(false)
  const viewer = useRef<HTMLElement>(null)
  const dish = menu.find((d) => d.id === dishId)

  useEffect(() => {
    void import('@google/model-viewer').catch(() => setModelFailed(true))
  }, [])

  useEffect(() => {
    const el = viewer.current
    if (!el) return
    const fail = () => setModelFailed(true)
    el.addEventListener('error', fail)
    return () => el.removeEventListener('error', fail)
  }, [dish])

  if (menuStatus !== 'ready') return <p className="splash">{t('common.loading')}</p>
  if (!dish) return <Navigate to="/home" replace />
  const safety = getDishSafety(dish, user)
  if (safety.result === 'DANGER' || !dish.hasAR) return <Navigate to={`/dish/${dish.id}`} replace />

  const name = dishName(dish, i18n.language)
  const say = () => speak(`${name}. ${t('kcal', { count: dish.calories })}. ${t(`safety.${safety.result}`)}`, i18n.language)

  return (
    <main className="ar-screen">
      <div className="ar-feed" aria-hidden={!modelFailed ? undefined : true}>
        <span className="ar-table" />
        {!modelFailed && createElement('model-viewer', {
          ref: viewer,
          class: 'ar-model',
          src: dish.modelUrl,
          poster: dish.image,
          alt: t('ar.modelAlt', { name }),
          ar: true,
          'ar-modes': 'webxr scene-viewer quick-look',
          'camera-controls': true,
          'auto-rotate': true,
          'shadow-intensity': '1',
        })}
        {modelFailed && (
          <div className="ar-plate">
            <img src={dish.image} alt={t('ar.modelAlt', { name })} />
          </div>
        )}
        <span className="ar-marker" />
        <Icon src={icons.cornerTL} size={28} mode="original" className="ar-corner tl" />
        <Icon src={icons.cornerTR} size={28} mode="original" className="ar-corner tr" />
        <Icon src={icons.cornerBR} size={28} mode="original" className="ar-corner br" />
        <Icon src={icons.cornerBL} size={28} mode="original" className="ar-corner bl" />
      </div>

      <div className="ar-top">
        <button type="button" className="icon-btn icon-btn-float" aria-label={t('common.close')} onClick={() => navigate(-1)}><Icon src={icons.close} size={20} /></button>
        <span className="ar-mode t-label"><Icon src={icons.cube} size={16} />{t('ar.mode')}</span>
        <button type="button" className="icon-btn icon-btn-float" aria-label={t('ar.voice')} disabled={!prefs.voiceGuidance} onClick={say}><Icon src={icons.volume} size={20} /></button>
      </div>
      <p className={`ar-safe t-label ${safety.result === 'SAFE' ? 'is-safe' : safety.result === 'UNAVAILABLE' ? 'is-unavailable' : 'is-caution'}`} role="status">
        <Icon src={safety.result === 'SAFE' ? icons.shieldCheck : safety.result === 'UNAVAILABLE' ? icons.info : icons.alert} size={18} />
        {safety.result === 'SAFE' ? t('ar.safe') : safety.result === 'UNAVAILABLE' ? t('ar.unavailable') : t('ar.caution')}
      </p>
      {modelFailed && <p className="ar-note t-caption">{t('ar.fallback')}</p>}

      <div className="ar-panel">
        <div className="row-between">
          <div>
            <p className="t-h4">{name}</p>
            <p className="t-body-sm text-secondary">{t('kcal', { count: dish.calories })} · {formatPrice(dish.price, i18n.language)}</p>
          </div>
          <button type="button" className="mic-btn" aria-label={t('aria.ask')} onClick={() => navigate('/aria', { state: { ask: t('aria.askAbout', { name }) } })}>
            <Icon src={icons.micLg} size={22} />
          </button>
        </div>
        <div className="row-gap">
          <Button variant="secondary" className="grow" onClick={() => navigate(`/dish/${dish.id}`)}>{t('ar.nutrition')}</Button>
          <Button variant="dark" className="grow" onClick={() => setSheet(true)}>{t('dish.ate')}</Button>
        </div>
      </div>
      <IntakeSheet dish={dish} open={sheet} onClose={() => setSheet(false)} />
    </main>
  )
}
