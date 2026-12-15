import { useTranslation } from 'react-i18next'
import type { Dish } from '../lib/api'
import type { SafetyResult } from '../safety/dishSafety'
import { Tag } from './Controls'
import { formatPrice, dishName } from '../lib/format'
import Icon from './Icon'
import { icons } from './icons'

type Props = {
  dish: Dish
  layout?: 'vertical' | 'horizontal'
  favourite?: boolean
  onOpen?: () => void
  onToggleFavourite?: () => void
  /** Price colour: accent red on menus, neutral on the blocked-dish alternative. */
  priceTone?: 'accent' | 'neutral'
  /** Guardian result. CAUTION and UNAVAILABLE get a labelled tag so the card is never read as safe. */
  status?: SafetyResult
  /** One-line reason shown under the name (ARIA recommendation cards, FR-REC-09). */
  reason?: string
}

/** Figma "Dish Card": vertical (menu rail/grid) and horizontal (lists, sheets). */
export default function DishCard({ dish, layout = 'vertical', favourite = false, onOpen, onToggleFavourite, priceTone = 'accent', status, reason }: Props) {
  const { t, i18n } = useTranslation()
  const name = dishName(dish, i18n.language)
  const favLabel = favourite ? t('favourites.remove', { name }) : t('favourites.add', { name })

  const heart = onToggleFavourite && (
    <button
      type="button"
      className={`dish-fav ${favourite ? 'is-on' : ''}`}
      aria-label={favLabel}
      aria-pressed={favourite}
      onClick={(e) => { e.stopPropagation(); onToggleFavourite() }}
    >
      <Icon src={icons.heart} size={layout === 'vertical' ? 18 : 20} />
    </button>
  )

  const body = (
    <div className="dish-body">
      <p className="dish-name t-label">{name}</p>
      <p className="dish-meta t-caption"><Icon src={icons.flame} size={14} />{t('kcal', { count: dish.calories })}</p>
      {(status === 'CAUTION' || status === 'UNAVAILABLE') && (
        <span className="dish-status"><Tag tone={status === 'CAUTION' ? 'warning' : 'neutral'}>{t(`safety.${status}`)}</Tag></span>
      )}
      {reason && <p className="dish-reason t-caption"><Icon src={icons.sparkle} size={14} className="text-accent" />{reason}</p>}
      <div className="dish-footer">
        {dish.price > 0 && <p className={`dish-price t-price ${priceTone === 'neutral' ? 'is-neutral' : ''}`}>{formatPrice(dish.price, i18n.language)}</p>}
        {layout === 'horizontal' && heart}
      </div>
    </div>
  )

  return (
    <article className={`dish-card dish-card-${layout}`}>
      <button type="button" className="dish-hit" onClick={onOpen} aria-label={t('dish.open', { name })} />
      <div className="dish-image">
        <img src={dish.image} alt="" loading="lazy" />
        {layout === 'vertical' && dish.hasAR && (
          <span className="dish-ar-tag t-label-sm"><Icon src={icons.cube} size={14} />AR</span>
        )}
        {layout === 'vertical' && heart}
      </div>
      {body}
    </article>
  )
}
