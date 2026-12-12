import { useMemo, useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { useTranslation } from 'react-i18next'
import AdvisoryNote from '../../ui/AdvisoryNote'
import Chip from '../../ui/Chip'
import DishCard from '../../ui/DishCard'
import Icon from '../../ui/Icon'
import SearchBar from '../../ui/SearchBar'
import { icons } from '../../ui/icons'
import { useApp, useUser } from '../../app/AppState'
import { CATEGORIES, LIGHT_KCAL } from '../../lib/options'
import { formatNumber } from '../../lib/format'
import { getDishSafety } from '../../safety/dishSafety'
import { useVoiceInput } from '../voice/useVoiceInput'
import type { Category } from '../../lib/api'

/** 04 Home — menu with ARIA picks. Dishes that match the user's allergens are hidden. */
export default function HomeScreen() {
  const { t, i18n } = useTranslation()
  const navigate = useNavigate()
  const user = useUser()
  const { menu, menuStatus, reloadMenu, favourites, toggleFavourite, remaining } = useApp()
  const [query, setQuery] = useState('')
  const [category, setCategory] = useState<Category | 'all'>('all')
  const [light, setLight] = useState(false)
  const voice = useVoiceInput((text) => setQuery(text))

  const visible = useMemo(() => menu.filter((d) => getDishSafety(d, user).result !== 'DANGER'), [menu, user])
  const hiddenCount = menu.length - visible.length

  const picks = useMemo(
    () => visible
      .filter((d) => getDishSafety(d, user).result === 'SAFE' && d.calories <= Math.max(remaining, 0))
      .sort((a, b) => (user.dietType === 'muscle-gain' ? b.protein - a.protein : a.calories - b.calories))
      .slice(0, 5),
    [visible, user, remaining],
  )

  const q = query.trim().toLowerCase()
  const explore = visible.filter((d) =>
    (category === 'all' || d.category === category) &&
    (!light || d.calories <= LIGHT_KCAL) &&
    (!q || d.name.toLowerCase().includes(q) || d.nameUr.includes(query.trim()) || d.ingredients.some((i) => i.includes(q))),
  )

  const card = (layout: 'vertical' | 'horizontal') => (d: (typeof menu)[number]) => (
    <DishCard key={d.id} dish={d} layout={layout} status={getDishSafety(d, user).result} favourite={favourites.includes(d.id)} onToggleFavourite={() => toggleFavourite(d.id)} onOpen={() => navigate(`/dish/${d.id}`)} />
  )

  return (
    <div className="home">
      <header className="home-header">
        <div className="brand brand-sm">
          <span className="brand-tile"><Icon src={icons.leafLg} size={18} /></span>
          <span className="t-h3">ZAAD</span>
        </div>
        <span className={`budget-pill t-label-sm ${remaining < 0 ? 'is-over' : ''}`}>
          <Icon src={icons.flameBudget} size={16} />
          {remaining >= 0 ? t('home.kcalLeft', { kcal: formatNumber(remaining, i18n.language) }) : t('home.kcalOver', { kcal: formatNumber(-remaining, i18n.language) })}
        </span>
        <Link to="/profile" className="avatar" aria-label={t('nav.profile')}>{user.name.charAt(0).toUpperCase()}</Link>
      </header>

      <div className="home-body">
        <div className="stack-1">
          <p className="t-body text-secondary">{t('home.greeting', { name: user.name.split(' ')[0] })}</p>
          <h1 className="t-h1">{t('home.title')}</h1>
        </div>

        <div className="search-row">
          <SearchBar value={query} onChange={setQuery} onVoice={voice.supported ? voice.start : undefined} />
          <button type="button" className="filter-btn" aria-label={t('home.filter')} onClick={() => { setCategory('all'); setLight(false) }}>
            <Icon src={icons.filter} size={20} />
          </button>
        </div>
        {voice.listening && <p className="t-caption text-secondary" role="status">{t('voice.listening')}</p>}

        <div className="chip-scroll" role="group" aria-label={t('home.categories')}>
          <Chip selected={category === 'all'} onClick={() => setCategory('all')}>{t('category.all')}</Chip>
          {CATEGORIES.map((c) => <Chip key={c} selected={category === c} onClick={() => setCategory(c)}>{t(`category.${c}`)}</Chip>)}
          <span className="chip-divider" aria-hidden="true" />
          <Chip selected={light} onClick={() => setLight((v) => !v)}>{t('filters.light')}</Chip>
        </div>

        <Link to="/scan" className="scan-banner">
          <span className="scan-banner-tile"><Icon src={icons.qr} size={24} /></span>
          <span className="scan-banner-text">
            <span className="t-h4">{t('home.scanTitle')}</span>
            <span className="t-body-sm">{t('home.scanBody')}</span>
          </span>
          <Icon src={icons.chevronRight} size={20} className="flip-rtl" />
        </Link>

        {menuStatus === 'loading' && <p className="t-body text-secondary">{t('common.loading')}</p>}
        {menuStatus === 'error' && (
          <div className="banner banner-warning">
            <p className="t-body-sm grow">{t('home.menuError')}</p>
            <button type="button" className="link link-btn t-label" onClick={reloadMenu}>{t('common.retry')}</button>
          </div>
        )}

        {menuStatus === 'ready' && !q && category === 'all' && !light && picks.length > 0 && (
          <section className="stack-3">
            <div className="row-between">
              <h2 className="t-h3 icon-heading"><Icon src={icons.sparkle} size={20} className="text-accent" />{t('home.picked')}</h2>
              <Link to="/aria" className="link t-label">{t('home.seeAll')}</Link>
            </div>
            <div className="card-rail">{picks.map(card('vertical'))}</div>
          </section>
        )}

        {menuStatus === 'ready' && (
          <section className="stack-3">
            <div className="row-between">
              <h2 className="t-h3">{t('home.explore')}</h2>
              <span className="t-body-sm text-secondary">{t('home.dishCount', { count: explore.length })}</span>
            </div>
            {explore.length ? <div className="card-grid">{explore.map(card('vertical'))}</div> : <p className="t-body text-secondary">{t('home.noResults')}</p>}
            {hiddenCount > 0 && <p className="t-caption text-tertiary hidden-note"><Icon src={icons.shield} size={14} />{t('home.hidden', { count: hiddenCount })}</p>}
            <AdvisoryNote />
          </section>
        )}
      </div>
    </div>
  )
}
