import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api, type Dish, type Profile } from '../lib/api'
import LanguageSwitch from '../ui/LanguageSwitch'
import DeviceCapabilityCheck from '../ui/DeviceCapabilityCheck'
import UrduVoiceCheck from '../ui/UrduVoiceCheck'
import DishDetailShell from '../features/dish-ar/DishDetailShell'
import QrMenuEntry from '../ui/QrMenuEntry'
import OnboardingForm from '../features/onboarding/OnboardingForm'
import type { OnboardingDraft } from '../features/onboarding/onboardingUtils'
import { requestedDishAfterProfile } from './guards/dishGuard'

export default function App() {
  const { t, i18n } = useTranslation()
  const isUrdu = (i18n.resolvedLanguage ?? i18n.language).startsWith('ur')
  const [profile, setProfile] = useState<Profile>()
  const [dishes, setDishes] = useState<Dish[]>([])
  const [selectedDish, setSelectedDish] = useState<Dish>()
  const [requestedDish, setRequestedDish] = useState<Dish>()
  const [profileGateOpen, setProfileGateOpen] = useState(false)
  const [menuOpen, setMenuOpen] = useState(false)
  const [error, setError] = useState(false)

  useEffect(() => {
    Promise.all([api.profile(), api.menu()])
      .then(([nextProfile, menu]) => {
        setProfile(nextProfile)
        setDishes(menu.dishes)
      })
      .catch(() => setError(true))
  }, [])

  function requestDish(dish: Dish) {
    setRequestedDish(dish)
    if (!profile?.profileComplete) {
      setProfileGateOpen(true)
      return
    }
    setSelectedDish(dish)
  }

  async function completeProfile(draft: OnboardingDraft) {
    if (!profile || !requestedDish) return
    try {
      const completedProfile = await api.completeProfile({
        language: draft.language,
        allergens: draft.allergens,
        dietType: draft.dietType,
        calorieGoal: Number(draft.calorieGoal),
      })
      setProfile(completedProfile)
      setProfileGateOpen(false)
      setSelectedDish(requestedDishAfterProfile(completedProfile, requestedDish))
    } catch {
      setError(true)
      throw new Error('Profile save failed')
    }
  }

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
          {!menuOpen && <QrMenuEntry onMenuOpen={() => setMenuOpen(true)} />}
          {menuOpen && <p className="api-state">{t('menuLoaded', { count: dishes.length })}</p>}
          {error && <p role="alert" className="api-state error">Unable to load the mock menu.</p>}
          {profile && <p className="api-state">{t('signedInAs', { name: profile.name })}</p>}
          {menuOpen && dishes.length > 0 && (
            <div className="dish-list" aria-label="Mock menu">
              {dishes.map((dish) => (
                <article className="dish-card" key={dish.id}>
                  <strong>{isUrdu ? dish.nameUr : dish.name}</strong>
                  <button type="button" onClick={() => requestDish(dish)}>{t('viewDish')}</button>
                </article>
              ))}
            </div>
          )}
          {profileGateOpen && requestedDish && (
            <div className="profile-gate" role="dialog" aria-labelledby="profile-gate-title">
              <h2 id="profile-gate-title">{t('profileRequired')}</h2>
              <p>{t('profileRequiredHelp', { name: isUrdu ? requestedDish.nameUr : requestedDish.name })}</p>
            <OnboardingForm onComplete={completeProfile} />
            </div>
          )}
          {selectedDish && (
            profile && <DishDetailShell key={selectedDish.id} dish={selectedDish} profile={profile} dishes={dishes} />
          )}
          <DeviceCapabilityCheck />
          <UrduVoiceCheck />
        </div>
      </section>
    </main>
  )
}
