import { createElement, lazy, Suspense, useEffect, useRef, useState } from 'react'
import { Navigate, useLocation, useNavigate, useParams } from 'react-router'
import { useTranslation } from 'react-i18next'
import AdvisoryNote from '../../ui/AdvisoryNote'
import BottomSheet from '../../ui/BottomSheet'
import Button from '../../ui/Button'
import Icon from '../../ui/Icon'
import { icons } from '../../ui/icons'
import IntakeSheet from './IntakeSheet'
import { useDishBudget } from './useDishBudget'
import { useApp } from '../../app/AppState'
import { capitalise, dishIngredients, dishName, formatNumber, formatPrice } from '../../lib/format'
import { speak } from '../voice/useVoiceInput'
import type { MarkerArPhase } from './MarkerArViewer'
import { BudgetBar } from '../../ui/Controls'

const MarkerArViewer = lazy(() => import('./MarkerArViewer'))

export type ArRenderMode = 'mode1' | 'mode2'

/**
 * 08 AR view (README_S3-HM-15 Frame #28, SRS Section 4.3).
 * - Mode 1: Screen-locked 3D viewer (<model-viewer>) with drag/pinch/zoom + 3s load fallback.
 * - Mode 2: Marker-anchored WebAR (MindAR.js + A-Frame/Three.js) over live rear camera feed.
 * - DANGER and UNAVAILABLE dishes never open here; CAUTION requires acknowledgement (NFR-UI-09).
 */
export default function ArViewScreen() {
  const { dishId } = useParams()
  const location = useLocation()
  const { t, i18n } = useTranslation()
  const navigate = useNavigate()
  const { menu, menuStatus, reloadMenu, safetyFor, prefs } = useApp()

  const [ackDishId, setAckDishId] = useState<string | undefined>(() =>
    location.state?.cautionAcknowledged ? dishId : undefined)
  const cautionAcknowledged = ackDishId === dishId
  const [mode, setMode] = useState<ArRenderMode>('mode1')
  const [modelReadyFor, setModelReadyFor] = useState<string | null>(null)
  const [modelFailedFor, setModelFailedFor] = useState<string | null>(null)
  const [fallbackBanner, setFallbackBanner] = useState<string>('')
  const [markerPhase, setMarkerPhase] = useState<MarkerArPhase>('idle')
  const [sheet, setSheet] = useState(false)
  const [nutritionOpen, setNutritionOpen] = useState(false)
  const [ingredientsOpen, setIngredientsOpen] = useState(false)
  const viewer = useRef<HTMLElement>(null)

  const dish = menu.find((d) => d.id === dishId)
  const hasModel = Boolean(dish?.modelUrl)
  const modelReady = Boolean(dish && modelReadyFor === dish.id)
  const modelFailed = !hasModel || Boolean(dish && modelFailedFor === dish.id)

  const result = dish && safetyFor(dish)?.result
  const canRender = dish?.hasAR && (result === 'SAFE' || (result === 'CAUTION' && cautionAcknowledged))

  const budget = useDishBudget(dish, !!canRender, sheet)

  useEffect(() => {
    if (!canRender || !hasModel || !dish) return
    const id = dish.id
    void import('@google/model-viewer').catch(() => setModelFailedFor(id))
  }, [canRender, hasModel, dish])

  // Bind load/error listeners and 3.5-second load timeout on <model-viewer> (SRS UC-03 E1).
  useEffect(() => {
    if (!canRender || mode !== 'mode1' || !hasModel || modelFailed || !dish) return
    const el = viewer.current
    if (!el) return
    const id = dish.id
    let loaded = false
    const onLoad = () => { loaded = true; setModelReadyFor(id) }
    const onFail = () => setModelFailedFor(id)
    el.addEventListener('load', onLoad)
    el.addEventListener('error', onFail)
    // Allow cold <model-viewer> chunk + 1-2 MB GLB download before falling back to photo (SRS UC-03 E1).
    const timer = window.setTimeout(() => {
      if (!loaded) setModelFailedFor(id)
    }, 8000)
    return () => {
      window.clearTimeout(timer)
      el.removeEventListener('load', onLoad)
      el.removeEventListener('error', onFail)
    }
  }, [canRender, dish, mode, hasModel, modelFailed])

  if (menuStatus === 'error') return <Button onClick={reloadMenu}>{t('common.retry')}</Button>
  if (menuStatus !== 'ready') return <p className="splash">{t('common.loading')}</p>
  if (!dish) return <Navigate to="/home" replace />

  if (!result) return <p className="splash" role="status">{t('common.loading')}</p>

  // DANGER and UNAVAILABLE never open AR view (SRS FR-ALG-06, NFR-SAFE-02, S3-HM-15 Frame #25).
  if (result === 'DANGER' || result === 'UNAVAILABLE' || !dish.hasAR) {
    return <Navigate to={`/dish/${dish.id}`} replace />
  }

  const name = dishName(dish, i18n.language)
  // Direct URL visit to a CAUTION dish still requires explicit acknowledgement (NFR-UI-09).
  if (result === 'CAUTION' && !cautionAcknowledged) {
    return (
      <main className="ar-screen ar-gate-screen">
        <div className="ar-gate-card card stack-3">
          <h1 className="t-h3">{name}</h1>
          <p className="t-body-sm text-secondary">{t('dish.cautionAckPrompt')}</p>
          <Button block variant="dark" onClick={() => setAckDishId(dish.id)}>{t('dish.understand')}</Button>
          <Button block variant="ghost" onClick={() => navigate(`/dish/${dish.id}`, { replace: true })}>{t('common.back')}</Button>
        </div>
      </main>
    )
  }

  const say = () => speak(`${name}. ${t('kcal', { count: dish.calories })}. ${t(`safety.${result}`)}`, i18n.language)

  function zoomMode1(direction: 'in' | 'out') {
    const el = viewer.current as (HTMLElement & { fieldOfView?: string }) | null
    if (!el) return
    el.fieldOfView = direction === 'in' ? '26deg' : '48deg'
  }

  function switchMode(next: ArRenderMode) {
    setFallbackBanner('')
    setMode(next)
  }

  function handleMode2Fallback(reason?: string) {
    setMode('mode1')
    setMarkerPhase('idle')
    if (reason) setFallbackBanner(reason)
  }

  const isMode2 = mode === 'mode2'

  return (
    <main className={`ar-screen ${isMode2 ? 'is-mode2' : 'is-mode1'}`}>
      {!isMode2 ? (
        <div className="ar-feed" aria-hidden={!modelFailed ? undefined : true}>
          <span className="ar-table" />
          {!modelFailed && hasModel && createElement('model-viewer', {
            ref: viewer,
            class: 'ar-model',
            src: dish.modelUrl,
            poster: dish.image,
            alt: t('ar.modelAlt', { name }),
            'camera-controls': true,
            'auto-rotate': true,
            'auto-rotate-delay': '0',
            'rotation-per-second': '24deg',
            'camera-orbit': '0deg 58deg auto',
            'environment-image': 'neutral',
            'tone-mapping': 'commerce',
            'shadow-intensity': '1',
            'shadow-softness': '1',
            exposure: '1.12',
            'touch-action': 'pan-y',
          })}
          {(modelFailed || !hasModel) && (
            <div className="ar-plate">
              <img src={dish.image} alt={t('ar.modelAlt', { name })} />
            </div>
          )}
          <span className="ar-marker" />
          <Icon src={icons.cornerTL} size={28} mode="original" className="ar-corner tl" />
          <Icon src={icons.cornerTR} size={28} mode="original" className="ar-corner tr" />
          <Icon src={icons.cornerBR} size={28} mode="original" className="ar-corner br" />
          <Icon src={icons.cornerBL} size={28} mode="original" className="ar-corner bl" />
          {!modelFailed && hasModel && (
            <div className="ar-zoom-controls" aria-label={t('ar.controls')}>
              <button type="button" className="icon-btn icon-btn-float" aria-label={t('ar.zoomOut')} onClick={() => zoomMode1('out')}>−</button>
              <button type="button" className="icon-btn icon-btn-float" aria-label={t('ar.zoomIn')} onClick={() => zoomMode1('in')}>+</button>
            </div>
          )}
        </div>
      ) : (
        <Suspense fallback={<div className="ar-marker-prompt"><p className="t-body" style={{ color: '#fff' }}>{t('common.loading')}</p></div>}>
          <MarkerArViewer
            key={dish.id}
            modelUrl={dish.modelUrl}
            dishName={name}
            onFallbackToMode1={handleMode2Fallback}
            onPhaseChange={setMarkerPhase}
          />
        </Suspense>
      )}

      <div className="ar-top">
        <button type="button" className="icon-btn icon-btn-float" aria-label={t('common.close')} onClick={() => navigate(-1)}>
          <Icon src={icons.close} size={20} />
        </button>

        <div className="ar-mode-switch" role="group" aria-label={t('ar.modeSwitchLabel')}>
          <button
            type="button"
            className={`ar-mode-btn t-label-sm ${!isMode2 ? 'is-active' : ''}`}
            aria-pressed={!isMode2}
            onClick={() => switchMode('mode1')}
          >
            <Icon src={icons.cube} size={16} />
            {t('ar.mode1')}
          </button>
          <button
            type="button"
            className={`ar-mode-btn t-label-sm ${isMode2 ? 'is-active' : ''}`}
            aria-pressed={isMode2}
            onClick={() => switchMode('mode2')}
          >
            <Icon src={icons.camera} size={16} />
            {t('ar.mode2')}
          </button>
        </div>

        <button type="button" className="icon-btn icon-btn-float" aria-label={t('ar.voice')} disabled={!prefs.voiceGuidance} onClick={say}>
          <Icon src={icons.volume} size={20} />
        </button>
      </div>

      <p className={`ar-safe t-label ${result === 'SAFE' ? 'is-safe' : 'is-caution'}`} role="status">
        <Icon src={result === 'SAFE' ? icons.shieldCheck : icons.alert} size={18} />
        {result === 'SAFE' ? t('ar.safe') : t('ar.caution')}
      </p>

      {!isMode2 && (modelFailed || !hasModel) && (
        <p className="ar-note t-caption">{fallbackBanner || t('ar.fallback')}</p>
      )}
      {!isMode2 && !modelFailed && hasModel && !modelReady && (
        <p className="ar-note t-caption" role="status">{t('ar.loadingModel')}</p>
      )}
      {!isMode2 && !modelFailed && hasModel && modelReady && fallbackBanner && (
        <p className="ar-note t-caption" role="status">{fallbackBanner}</p>
      )}

      <div className="ar-panel">
        <div className="row-between">
          <div>
            <p className="t-h4">{name}</p>
            <p className="t-body-sm text-secondary">
              {t('kcal', { count: dish.calories })}
              {dish.price > 0 ? ` · ${formatPrice(dish.price, i18n.language)}` : ''}
            </p>
          </div>
          <button
            type="button"
            className="mic-btn"
            aria-label={t('aria.ask')}
            onClick={() => navigate('/aria', { state: { ask: t('aria.askAbout', { name }) } })}
          >
            <Icon src={icons.micLg} size={22} />
          </button>
        </div>

        <p className="t-caption text-secondary ar-gesture-hint">
          {isMode2
            ? (markerPhase === 'tracking' ? t('ar.gestureHintMode2Tracking') : t('ar.gestureHintMode2'))
            : t('ar.gestureHintMode1')}
        </p>

        <div className="ar-actions-grid">
          <Button variant="secondary" onClick={() => setNutritionOpen(true)}>{t('ar.nutrition')}</Button>
          <Button variant="secondary" onClick={() => setIngredientsOpen(true)}>{t('dish.ingredients')}</Button>
          <Button variant="dark" onClick={() => setSheet(true)}>{t('dish.ate')}</Button>
        </div>
      </div>

      <BottomSheet open={nutritionOpen} onClose={() => setNutritionOpen(false)} labelledBy="ar-nutrition-title">
        <h2 id="ar-nutrition-title" className="t-h3">{t('dish.nutrition')} — {name}</h2>
        <div className="nutrition-grid">
          <div><p className="t-h3">{formatNumber(dish.calories, i18n.language)}</p><p className="t-caption text-secondary">kcal</p></div>
          <div><p className="t-h3">{t('dish.grams', { count: dish.protein })}</p><p className="t-caption text-secondary">{t('dish.protein')}</p></div>
          <div><p className="t-h3">{t('dish.grams', { count: dish.carbs })}</p><p className="t-caption text-secondary">{t('dish.carbs')}</p></div>
          <div><p className="t-h3">{t('dish.grams', { count: dish.fat })}</p><p className="t-caption text-secondary">{t('dish.fat')}</p></div>
        </div>
        <hr className="divider" />
        {budget ? <>
        <p className={`t-label ${budget.fits ? '' : 'text-error'}`}>
          {budget.fits
            ? t('dish.fits', { share: Math.round((budget.added / budget.goal) * 100), goal: formatNumber(budget.goal, i18n.language) })
            : t('dish.over', { kcal: formatNumber(-budget.left, i18n.language) })}
        </p>
        <BudgetBar consumed={budget.consumed} adding={budget.added} goal={budget.goal} label={t('dish.budgetLabel')} />
        <div className="budget-legend t-caption text-secondary">
          <span>{t('dish.legendEaten', { eaten: formatNumber(budget.consumed, i18n.language), dish: formatNumber(budget.added, i18n.language) })}</span>
          <span>{t('dish.legendGoal', { goal: formatNumber(budget.goal, i18n.language) })}</span>
        </div>
        </> : <p role="status">{t(budget === undefined ? 'common.loading' : 'intake.unavailable')}</p>}
        <AdvisoryNote />
        <Button block variant="dark" onClick={() => setNutritionOpen(false)}>{t('common.close')}</Button>
      </BottomSheet>

      <BottomSheet open={ingredientsOpen} onClose={() => setIngredientsOpen(false)} labelledBy="ar-ingredients-title">
        <h2 id="ar-ingredients-title" className="t-h3">{t('dish.ingredients')} · {name}</h2>
        <div className="chip-wrap">
          {dishIngredients(dish, i18n.language).length
            ? dishIngredients(dish, i18n.language).map((item) => (
                <span key={item} className={`ar-ing-chip t-label-sm ${/may contain|traces|shared|آثار|مشترکہ|آمیزش/i.test(item) ? 'is-risky' : ''}`}>
                  {i18n.language.startsWith('ur') ? item : capitalise(item)}
                </span>
              ))
            : <p className="t-body text-secondary">{t('dish.noIngredients')}</p>}
        </div>
        <AdvisoryNote />
        <Button block variant="dark" onClick={() => setIngredientsOpen(false)}>{t('common.close')}</Button>
      </BottomSheet>

      <IntakeSheet key={dish.id} dish={dish} budget={budget} open={sheet} onClose={() => setSheet(false)} />
    </main>
  )
}
