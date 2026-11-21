import { lazy, Suspense } from 'react'
import { useTranslation } from 'react-i18next'
import type { Dish, Profile } from '../../lib/api'
import { getDishSafety } from '../../safety/dishSafety'

const ModelViewerPanel = lazy(() => import('./ModelViewerPanel'))

type Props = { dish: Dish; profile: Profile }

export default function DishDetailShell({ dish, profile }: Props) {
  const { t, i18n } = useTranslation()
  const isUrdu = (i18n.resolvedLanguage ?? i18n.language).startsWith('ur')
  const safety = getDishSafety(dish, profile)
  const dishName = isUrdu ? dish.nameUr : dish.name
  const safeAlternative = safety === 'DANGER' ? 'Chicken Biryani' : ''

  return (
    <section className={`dish-detail-shell safety-${safety.toLowerCase()}`} aria-labelledby="dish-detail-title">
      <div className="dish-detail-heading">
        <h2 id="dish-detail-title">{dishName}</h2>
        <span className="safety-badge">{t(`safety.${safety}`)}</span>
      </div>
      {safety === 'DANGER' ? (
        <div className="danger-panel" role="alert">
          <p>{t('dangerBlocked', { name: dishName })}</p>
          <p>{t('safeAlternative', { name: safeAlternative })}</p>
        </div>
      ) : (
        <>
          {safety === 'CAUTION' && <p className="caution-panel" role="status">{t('cautionWarning')}</p>}
          <Suspense fallback={<p className="api-state">{t('loadingViewer')}</p>}>
            <ModelViewerPanel modelUrl={dish.modelUrl} poster={dish.thumbnail} alt={dishName} />
          </Suspense>
        </>
      )}
    </section>
  )
}
