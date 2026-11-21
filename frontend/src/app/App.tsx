import { lazy, Suspense, useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api, type Dish, type Profile } from '../lib/api'
import LanguageSwitch from '../ui/LanguageSwitch'
import DeviceCapabilityCheck from '../ui/DeviceCapabilityCheck'
import UrduVoiceCheck from '../ui/UrduVoiceCheck'

const ModelViewerPanel = lazy(() => import('../features/dish-ar/ModelViewerPanel'))

export default function App() {
  const { t, i18n } = useTranslation()
  const isUrdu = (i18n.resolvedLanguage ?? i18n.language).startsWith('ur')
  const [profile, setProfile] = useState<Profile>()
  const [dishes, setDishes] = useState<Dish[]>([])
  const [selectedDish, setSelectedDish] = useState<Dish>()
  const [error, setError] = useState(false)

  useEffect(() => {
    Promise.all([api.profile(), api.menu()])
      .then(([nextProfile, menu]) => {
        setProfile(nextProfile)
        setDishes(menu.dishes)
      })
      .catch(() => setError(true))
  }, [])

  return (
    <main className="app-shell">
      <section className="welcome-card" aria-labelledby="app-title">
        <div className="card-header">
          <div>
            <p className="eyebrow">AR MENU</p>
            <h1 id="app-title">ZAAD</h1>
          </div>
          <LanguageSwitch />
        </div>
        <div className="welcome-copy">
          <p className="welcome-title">{t('welcome')}</p>
          <p className="tagline">{t('tagline')}</p>
          {error && <p role="alert" className="api-state error">Unable to load the mock menu.</p>}
          {profile && <p className="api-state">{t('signedInAs', { name: profile.name })}</p>}
          {dishes.length > 0 && (
            <div className="dish-list" aria-label="Mock menu">
              {dishes.map((dish) => (
                <article className="dish-card" key={dish.id}>
                  <strong>{isUrdu ? dish.nameUr : dish.name}</strong>
                  <button type="button" onClick={() => setSelectedDish(dish)}>{t('viewDish')}</button>
                </article>
              ))}
            </div>
          )}
          {selectedDish && (
            <Suspense fallback={<p className="api-state">{t('loadingViewer')}</p>}>
              <ModelViewerPanel
                modelUrl={selectedDish.modelUrl}
                poster={selectedDish.thumbnail}
                alt={isUrdu ? selectedDish.nameUr : selectedDish.name}
              />
            </Suspense>
          )}
          <DeviceCapabilityCheck />
          <UrduVoiceCheck />
        </div>
      </section>
    </main>
  )
}
