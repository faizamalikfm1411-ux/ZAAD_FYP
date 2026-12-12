import { useTranslation } from 'react-i18next'
import type { Dish } from '../lib/api'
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
}

/** Figma "Dish Card": vertical (menu rail/grid) and horizontal (lists, sheets). */
export default function DishCard({ dish, layout = 'vertical', favourite = false, onOpen, onToggleFavourite, priceTone = 'accent' }: Props) {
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
      <div className="dish-footer">
        <p className={`dish-price t-price ${priceTone === 'neutral' ? 'is-neutral' : ''}`}>{formatPrice(dish.price, i18n.language)}</p>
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
