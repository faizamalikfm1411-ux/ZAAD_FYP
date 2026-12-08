import { lazy, Suspense, useState } from 'react'
import { useTranslation } from 'react-i18next'
import type { Dish, Profile } from '../../lib/api'
import { getDishSafety } from '../../safety/dishSafety'
import SafetyBanner from '../../ui/SafetyBanner'

const ModelViewerPanel = lazy(() => import('./ModelViewerPanel'))

type Props = { dish: Dish; profile: Profile; dishes: Dish[] }

export default function DishDetailShell({ dish, profile, dishes }: Props) {
  const { t, i18n } = useTranslation()
  const isUrdu = (i18n.resolvedLanguage ?? i18n.language).startsWith('ur')
  const safety = getDishSafety(dish, profile)
  const [cautionAcknowledged, setCautionAcknowledged] = useState(false)
  const dishName = isUrdu ? dish.nameUr : dish.name
  const alternative = dishes.find((candidate) => candidate.id !== dish.id && getDishSafety(candidate, profile) === 'SAFE')
  const alternativeName = alternative ? (isUrdu ? alternative.nameUr : alternative.name) : t('noSafeAlternative')

  return (
    <section className={`dish-detail-shell safety-${safety.toLowerCase()}`} aria-labelledby="dish-detail-title">
      <div className="dish-detail-heading">
        <h2 id="dish-detail-title">{dishName}</h2>
        <span className="safety-badge">{t(`safety.${safety}`)}</span>
      </div>
      <div className="dish-nutrition" aria-label={t('nutritionSummary')}>
        <span>{t('calories', { count: dish.calories })}</span>
        <span>{t('dailyGoal', { count: profile.calorieGoal })}</span>
      </div>
      <SafetyBanner
        result={safety}
        dishName={dishName}
        alternative={alternativeName}
        acknowledged={cautionAcknowledged}
        onAcknowledge={() => setCautionAcknowledged(true)}
      />
      {safety === 'DANGER' ? null : safety === 'CAUTION' && !cautionAcknowledged ? null : (
        <>
          <Suspense fallback={<p className="api-state">{t('loadingViewer')}</p>}>
            <ModelViewerPanel modelUrl={dish.modelUrl} poster={dish.thumbnail} alt={dishName} />
          </Suspense>
        </>
      )}
    </section>
  )
}
