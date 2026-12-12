import { lazy, Suspense, useState } from 'react'
import { useTranslation } from 'react-i18next'
import type { Dish, Profile } from '../../lib/api'
import { getDishSafety, shouldMountViewer } from '../../safety/dishSafety'
import SafetyBanner from '../../ui/SafetyBanner'
import { api } from '../../lib/api'

const ModelViewerPanel = lazy(() => import('./ModelViewerPanel'))
const MarkerArViewer = lazy(() => import('./MarkerArViewer'))
type Props = { dish: Dish; profile: Profile; dishes: Dish[] }

export default function DishDetailShell({ dish, profile, dishes }: Props) {
  const { t, i18n } = useTranslation()
  const isUrdu = (i18n.resolvedLanguage ?? i18n.language).startsWith('ur')
  const safety = getDishSafety(dish, profile)
  const [cautionAcknowledged, setCautionAcknowledged] = useState(false)
  const [intakeMessage, setIntakeMessage] = useState('')
  const dishName = isUrdu ? dish.nameUr : dish.name
  const alternative = dishes.find((candidate) => candidate.id !== dish.id && getDishSafety(candidate, profile) === 'SAFE')
  const alternativeName = alternative ? (isUrdu ? alternative.nameUr : alternative.name) : t('noSafeAlternative')
  const canUseDish = shouldMountViewer(safety, cautionAcknowledged)

  return (
    <section className={`dish-detail-shell safety-${safety.toLowerCase()}`} aria-labelledby="dish-detail-title">
      <p className="section-kicker">{t('design.dishAbout')} / {t('calories', { count: dish.calories })}</p>
      <div className="dish-detail-heading"><h1 id="dish-detail-title">{dishName}</h1><span className="safety-badge">{t(`safety.${safety}`)}</span></div>
      <p className="dish-detail-description">{isUrdu ? dish.descriptionUr : dish.description}</p>
      <div className="dish-detail-grid">
        <div className="dish-preview">
          <h2>{t('design.dishExperience')}</h2>
          {canUseDish ? <>
            <p>{t('design.dishExperienceHelp')}</p>
            <Suspense fallback={<p className="model-viewer-loading" role="status">{t('loadingViewer')}</p>}><ModelViewerPanel modelUrl={dish.modelUrl} poster={dish.thumbnail} alt={dishName} /></Suspense>
            <Suspense fallback={<p className="api-state">{t('arStarting')}</p>}><MarkerArViewer modelUrl={dish.modelUrl} /></Suspense>
          </> : <div className="preview-blocked"><span className="callout-symbol" aria-hidden="true">!</span><p>{safety === 'CAUTION' ? t('viewerNeedsAcknowledgement') : t(`safetyMessage.${safety}`, { name: dishName })}</p></div>}
        </div>
        <div className="dish-info-panel">
          <h2>{t('design.dishIngredients')}</h2>
          <ul className="ingredients-list">{dish.ingredients.map((ingredient) => <li key={ingredient}>{ingredient}</li>)}</ul>
          <h2>{t('design.dishSafety')}</h2>
          <SafetyBanner result={safety} dishName={dishName} alternative={alternativeName} acknowledged={cautionAcknowledged} onAcknowledge={() => setCautionAcknowledged(true)} />
          {canUseDish && <section className="nutrition-section"><h2>{t('design.dishNutrition')}</h2><p>{t('design.dishNutritionHelp')}</p><div className="action-row">
            <button type="button" className="device-button" onClick={() => void api.evaluateIntake(dish.id).then((result) => setIntakeMessage(t('calorieResult', { status: t(`intakeStatus.${result.status}`), remaining: result.remainingAfter ?? t('unavailable') }))).catch(() => setIntakeMessage(t('calorieUnavailable')))}>{t('checkCalories')}</button>
            <button type="button" className="onboarding-next" onClick={() => void api.confirmIntake(dish.id, crypto.randomUUID()).then((result) => setIntakeMessage(t(result.applied ? 'intakeConfirmed' : 'intakeAlreadyRecorded', { remaining: result.remaining }))).catch(() => setIntakeMessage(t('intakeConfirmFailed')))}>{t('confirmConsumed')}</button>
          </div></section>}
          {intakeMessage && <p role="status" className="api-state">{intakeMessage}</p>}
        </div>
      </div>
    </section>
  )
}
