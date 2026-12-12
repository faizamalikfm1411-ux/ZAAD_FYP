import { useEffect, useRef, useState } from 'react'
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
import DishArtwork from '../ui/DishArtwork'
import MarkerCardGuide from '../ui/MarkerCardGuide'

import { live } from '../lib/live'
import { SignIn, AriaQuestion } from './LiveForms'

type Page = 'home' | 'menu' | 'marker'

export default function App() {
  const [authenticated, setAuthenticated] = useState(!live)
  return authenticated ? <MenuApp /> : <SignIn done={() => setAuthenticated(true)} />
}

function MenuApp() {
  const { t, i18n } = useTranslation()
  const isUrdu = (i18n.resolvedLanguage ?? i18n.language).startsWith('ur')
  const [profile, setProfile] = useState<Profile>()
  const [dishes, setDishes] = useState<Dish[]>([])
  const [selectedDish, setSelectedDish] = useState<Dish>()
  const [requestedDish, setRequestedDish] = useState<Dish>()
  const [profileGateOpen, setProfileGateOpen] = useState(false)
  const [tableCode, setTableCode] = useState('')
  const [page, setPage] = useState<Page>('home')
  const [query, setQuery] = useState('')
  const [category, setCategory] = useState('all')
  const [error, setError] = useState(false)
  const [loading, setLoading] = useState(true)
  const content = useRef<HTMLElement>(null)

  useEffect(() => {
    let active = true
    Promise.all([api.profile(), api.menu()])
      .then(([nextProfile, menu]) => {
        if (!active) return
        setProfile(nextProfile)
        setDishes(menu.dishes)
      })
      .catch(() => { if (active) setError(true) })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [])

  useEffect(() => {
    content.current?.focus({ preventScroll: true })
    window.scrollTo({ top: 0, behavior: 'instant' })
  }, [page, selectedDish, profileGateOpen])

  function navigate(next: Page) {
    setSelectedDish(undefined)
    setRequestedDish(undefined)
    setProfileGateOpen(false)
    setPage(next)
  }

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
    const completedProfile = await api.completeProfile({
      language: draft.language, allergens: draft.allergens,
      dietType: draft.dietType, calorieGoal: Number(draft.calorieGoal),
    })
    setProfile(completedProfile)
    setProfileGateOpen(false)
    setSelectedDish(requestedDishAfterProfile(completedProfile, requestedDish))
  }

  const categories = [...new Set(dishes.map((dish) => dish.category))]
  const categoryName = (value: string) => t(`design.categories.${value}`, { defaultValue: value })
  const filteredDishes = dishes.filter((dish) =>
    (category === 'all' || dish.category === category) &&
    `${dish.name} ${dish.nameUr} ${dish.description} ${dish.descriptionUr}`.toLocaleLowerCase().includes(query.toLocaleLowerCase().trim()),
  )
  const hasDetail = selectedDish || profileGateOpen

  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content">{t('design.skipContent')}</a>
      <div className="brand-pattern" aria-hidden="true" />
      <header className="site-header">
        <button className="brand" aria-label={t('design.home')} onClick={() => navigate('home')}>
          <span className="brand-mark" aria-hidden="true">◒</span><span>ZAAD<small>{t('tagline')}</small></span>
        </button>
        <nav className="main-nav" aria-label={t('design.navigation')}>
          {(['home', 'menu', 'marker'] as const).map((item) => <button key={item} className={page === item ? 'active' : ''} aria-current={page === item ? 'page' : undefined} onClick={() => navigate(item)}>{t(`design.${item}`)}</button>)}
        </nav>
        {live && <button className="text-button" onClick={() => window.location.reload()}>{isUrdu ? t('signOutLive') : 'Sign out'}</button>}
        <LanguageSwitch />
      </header>
      <main id="main-content" className="main-content" tabIndex={-1} ref={content}>
        {(!live || import.meta.env.MODE === 'team') && <div className="demo-notice"><span className="status-dot" />{t('design.demoNotice')}</div>}
        {page === 'home' && <>
          <section className="home-hero">
            <div className="hero-copy">
              <p className="section-kicker"><span className="small-star" aria-hidden="true">✳</span> {t('design.heroEyebrow')}</p>
              <h1>{t('design.heroTitle')}<br /><em>{t('design.heroAccent')}</em></h1>
              <p className="lead">{t('design.heroIntro')}</p>
              <div className="action-row"><button className="primary-button" onClick={() => navigate('menu')}>{t('design.browseMenu')} <span aria-hidden="true">↗</span></button><button className="text-button" onClick={() => navigate('marker')}>{t('design.meetCard')} <span aria-hidden="true">→</span></button></div>
              <div className="hero-features"><span>{t('design.featureSafety')}</span><span>{t('design.feature3d')}</span><span>{t('design.featureLanguages')}</span></div>
            </div>
            <button className="hero-card-preview" onClick={() => navigate('marker')} aria-label={t('design.meetCard')}>
              <span className="preview-orbit" aria-hidden="true" /><span className="preview-label">{t('design.yourTableCard')}</span>
              <img src="/ar-demo/marker-card-v2.png" alt={t('design.markerAlt')} width="1240" height="1748" />
              <span className="preview-sticker">{t('design.lookCloser')} <span aria-hidden="true">↗</span></span>
            </button>
          </section>
          <section className="how-section" aria-labelledby="how-title"><div className="section-heading"><div><p className="section-kicker">{t('design.simpleStart')}</p><h2 id="how-title">{t('design.howTitle')}</h2></div><p>{t('design.howIntro')}</p></div><div className="steps-grid">{[1, 2, 3].map((step) => <article key={step}><span className="step-number">0{step}</span><h3>{t(`design.homeStep${step}`)}</h3><p>{t(`design.homeStep${step}Help`)}</p></article>)}</div></section>
        </>}
        {page === 'marker' && <MarkerCardGuide onOpenMenu={() => navigate('menu')} />}
        {page === 'menu' && !tableCode && <section className="entry-layout"><div className="entry-copy"><p className="section-kicker">{t('design.menu')}</p><h1>{t('design.tableTitle')}</h1><p className="lead">{t('design.tableIntro')}</p><div className="entry-tip"><span className="step-number">01</span><p>{t('design.tableHint')}<strong dir="ltr">ZAAD-TABLE-01</strong></p></div><button className="text-button" onClick={() => navigate('marker')}>{t('design.needCard')} <span aria-hidden="true">↗</span></button></div><QrMenuEntry onMenuOpen={setTableCode} /></section>}
        {page === 'menu' && tableCode && !hasDetail && <section className="menu-section" aria-labelledby="menu-title">
          <div className="section-heading menu-heading"><div><p className="section-kicker">{t('design.atYourTable')} <span dir="ltr">01</span></p><h1 id="menu-title">{t('design.menuTitle')}</h1><p className="lead">{t('design.menuIntro')}</p></div><button className="table-chip" onClick={() => { setTableCode(''); setQuery(''); setCategory('all') }}>{t('design.changeTable')} <span aria-hidden="true">↗</span></button></div>
          {live && profile?.profileComplete && <AriaQuestion ur={isUrdu} />}
          <div className="menu-toolbar"><div className="category-tabs" aria-label={t('design.filterCategory')}><button className={category === 'all' ? 'selected' : ''} aria-pressed={category === 'all'} onClick={() => setCategory('all')}>{t('design.allDishes')}</button>{categories.map((item) => <button key={item} className={category === item ? 'selected' : ''} aria-pressed={category === item} onClick={() => setCategory(item)}>{categoryName(item)}</button>)}</div><label className="search-field"><span aria-hidden="true">⌕</span><span className="sr-only">{t('design.searchDishes')}</span><input type="search" value={query} onChange={(event) => setQuery(event.target.value)} placeholder={t('design.searchDishes')} /></label></div>
          {loading ? <p className="empty-state" role="status">{t('design.menuLoading')}</p> : error ? <div className="empty-state" role="alert"><h3>{t('design.menuError')}</h3><button className="secondary-button" onClick={() => window.location.reload()}>{t('design.retry')}</button></div> : <>
            <p className="results-count" aria-live="polite">{t('design.dishCount', { count: filteredDishes.length })}</p>
            <div className="dish-list">{filteredDishes.map((dish) => <article className={`dish-card dish-${dish.id}`} key={dish.id}><div className="dish-visual"><span className="dish-category">{categoryName(dish.category)}</span><DishArtwork dishId={dish.id} /><span className="illustration-label">{t('design.illustration')}</span></div><div className="dish-card-body"><div className="dish-card-title"><h2>{isUrdu ? dish.nameUr : dish.name}</h2><span className="dish-calories">{t('calories', { count: dish.calories })}</span></div><p>{isUrdu ? dish.descriptionUr : dish.description}</p><button onClick={() => requestDish(dish)}>{t('design.exploreDish')} <span aria-hidden="true">↗</span></button></div></article>)}</div>
            {filteredDishes.length === 0 && <div className="empty-state"><h3>{t('design.noDishes')}</h3><button className="secondary-button" onClick={() => { setQuery(''); setCategory('all') }}>{t('design.clearFilters')}</button></div>}
          </>}
          <div className="menu-ar-callout"><span className="callout-symbol" aria-hidden="true">✳</span><div><h3>{t('design.tryArTitle')}</h3><p>{t('design.tryArHelp')}</p></div><button className="secondary-button" onClick={() => navigate('marker')}>{t('design.marker')} <span aria-hidden="true">↗</span></button></div>
        </section>}
        {page === 'menu' && hasDetail && <div className="dish-page"><button className="text-button back-button" onClick={() => { setSelectedDish(undefined); setProfileGateOpen(false) }}>{t('design.backMenu')}</button>
          {profileGateOpen && requestedDish && <section className="profile-gate" aria-labelledby="profile-gate-title"><p className="section-kicker">{t('design.personalise')}</p><h1 id="profile-gate-title">{t('profileRequired')}</h1><p>{t('profileRequiredHelp', { name: isUrdu ? requestedDish.nameUr : requestedDish.name })}</p><OnboardingForm onComplete={completeProfile} /></section>}
          {selectedDish && profile && <DishDetailShell key={selectedDish.id} dish={selectedDish} profile={profile} dishes={dishes} />}
        </div>}
      </main>
      <footer className="site-footer"><div><strong>ZAAD<span className="footer-dot">.</span></strong><p>{t('design.footerLine')}</p></div><button className="text-button" onClick={() => navigate('marker')}>{t('design.marker')} <span aria-hidden="true">↗</span></button><details className="device-tools"><summary>{t('design.deviceTools')}</summary><DeviceCapabilityCheck /><UrduVoiceCheck /></details></footer>
    </div>
  )
}
