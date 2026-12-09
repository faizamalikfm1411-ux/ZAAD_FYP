import { lazy, Suspense, useState } from 'react'
import { useTranslation } from 'react-i18next'
import type { Dish, Profile } from '../../lib/api'
import { getDishSafety } from '../../safety/dishSafety'
import SafetyBanner from '../../ui/SafetyBanner'
import { api } from '../../lib/api'

const ModelViewerPanel = lazy(() => import('./ModelViewerPanel'))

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

  return (
    <section className={`dish-detail-shell safety-${safety.toLowerCase()}`} aria-labelledby="dish-detail-title">
      <div className="dish-detail-heading">
        <h2 id="dish-detail-title">{dishName}</h2>
        <span className="safety-badge">{t(`safety.${safety}`)}</span>
      </div>
      <SafetyBanner
        result={safety}
        dishName={dishName}
        alternative={alternativeName}
        acknowledged={cautionAcknowledged}
        onAcknowledge={() => setCautionAcknowledged(true)}
      />
      {safety !== 'DANGER' && (
        <button type="button" className="device-button" onClick={() => void api.evaluateIntake(dish.id).then((result) => setIntakeMessage(`Calorie check: ${result.status}. ${result.remainingAfter} kcal would remain.`)).catch(() => setIntakeMessage('Calorie check unavailable. Confirming intake is still a separate action.'))}>
          Check calorie budget
        </button>
      )}
      {intakeMessage && <p role="status" className="api-state">{intakeMessage}</p>}
      {safety !== 'DANGER' && (
        <button type="button" className="onboarding-next" onClick={() => void api.confirmIntake(dish.id, crypto.randomUUID()).then((result) => setIntakeMessage(result.applied ? `Intake confirmed. ${result.remaining} kcal remain today.` : `Already recorded. ${result.remaining} kcal remain today.`)).catch(() => setIntakeMessage('Could not confirm intake. Make sure your profile and backend are ready.'))}>
          I ate this
        </button>
      )}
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
