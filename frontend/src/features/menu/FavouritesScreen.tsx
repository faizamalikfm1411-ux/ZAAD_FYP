import { useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { useTranslation } from 'react-i18next'
import AdvisoryNote from '../../ui/AdvisoryNote'
import Chip from '../../ui/Chip'
import Icon from '../../ui/Icon'
import { icons } from '../../ui/icons'
import { Tag, type TagTone } from '../../ui/Controls'
import { useApp, useUser } from '../../app/AppState'
import { dishName, formatPrice } from '../../lib/format'
import { getDishSafety } from '../../safety/dishSafety'
import type { Category } from '../../lib/api'
import { CATEGORIES } from '../../lib/options'

const tone: Record<string, TagTone> = { SAFE: 'success', CAUTION: 'warning', DANGER: 'error', UNAVAILABLE: 'neutral' }
type Filter = 'all' | 'safe' | Category

/** 11 Favourites — every saved dish with its live safety tag. */
export default function FavouritesScreen() {
  const { t, i18n } = useTranslation()
  const navigate = useNavigate()
  const user = useUser()
  const { menu, favourites, toggleFavourite } = useApp()
  const [filter, setFilter] = useState<Filter>('all')
  const saved = menu.filter((d) => favourites.includes(d.id))
  const shown = saved.filter((d) =>
    filter === 'all' ? true : filter === 'safe' ? getDishSafety(d, user).result === 'SAFE' : d.category === filter,
  )
  const topCategory = Object.entries(saved.reduce<Record<string, number>>((acc, d) => ({ ...acc, [d.category]: (acc[d.category] ?? 0) + 1 }), {}))
    .sort((a, b) => b[1] - a[1])[0]?.[0]

  return (
    <div className="screen-pad stack-4">
      <div className="row-between title-row">
        <h1 className="t-h1">{t('nav.favourites')}</h1>
        <span className="t-body text-secondary">{t('home.dishCount', { count: saved.length })}</span>
      </div>
      <div className="chip-scroll">
        {(['all', 'safe', ...CATEGORIES] as Filter[]).map((f) => (
          <Chip key={f} selected={filter === f} onClick={() => setFilter(f)}>{f === 'safe' ? t('favourites.safe') : t(`category.${f}`)}</Chip>
        ))}
      </div>
      {topCategory && (
        <div className="insight">
          <span className="insight-avatar"><Icon src={icons.sparkleDark} size={18} /></span>
          <p className="t-body-sm">{t('favourites.insight', { category: t(`category.${topCategory}`) })}</p>
        </div>
      )}
      {saved.length === 0 && (
        <div className="empty stack-2">
          <Icon src={icons.heart} size={32} className="text-tertiary" />
          <p className="t-h4">{t('favourites.emptyTitle')}</p>
          <p className="t-body text-secondary">{t('favourites.emptyBody')}</p>
          <Link className="link t-label" to="/home">{t('favourites.browse')}</Link>
        </div>
      )}
      <ul className="fav-list">
        {shown.map((d) => {
          const result = getDishSafety(d, user).result
          const name = dishName(d, i18n.language)
          return (
            <li key={d.id} className="fav-row">
              <button type="button" className="dish-hit" aria-label={t('dish.open', { name })} onClick={() => navigate(`/dish/${d.id}`)} />
              <img src={d.image} alt="" className={result === 'DANGER' ? 'is-dim' : ''} />
              <div className="fav-text">
                <p className="t-label">{name}</p>
                <p className="t-caption text-secondary">{t('kcal', { count: d.calories })} · {formatPrice(d.price, i18n.language)}</p>
                <Tag tone={tone[result]}>{t(`safety.${result}`)}</Tag>
              </div>
              <button type="button" className="dish-fav is-on" aria-pressed="true" aria-label={t('favourites.remove', { name })} onClick={() => toggleFavourite(d.id)}>
                <Icon src={icons.heartFilled} size={22} mode="original" />
              </button>
            </li>
          )
        })}
      </ul>
      {saved.length > 0 && <AdvisoryNote />}
    </div>
  )
}
