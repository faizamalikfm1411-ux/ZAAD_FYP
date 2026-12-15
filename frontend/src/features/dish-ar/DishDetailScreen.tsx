import { useState } from 'react'
import { Navigate, useNavigate, useParams } from 'react-router'
import { useTranslation } from 'react-i18next'
import AllergenBanner from '../../ui/AllergenBanner'
import Button from '../../ui/Button'
import DishCard from '../../ui/DishCard'
import Icon from '../../ui/Icon'
import { icons } from '../../ui/icons'
import { BackButton, BudgetBar } from '../../ui/Controls'
import IntakeSheet from './IntakeSheet'
import { useApp, useUser } from '../../app/AppState'
import { capitalise, dishName, formatList, formatNumber, formatPrice } from '../../lib/format'
import { getDishSafety, matchingIngredients, safeAlternative } from '../../safety/dishSafety'

/** 05/06 Dish detail — SAFE and CAUTION show nutrition and actions; DANGER blocks the dish. */
export default function DishDetailScreen() {
  const { dishId } = useParams()
  const { t, i18n } = useTranslation()
  const navigate = useNavigate()
  const user = useUser()
  const { menu, menuStatus, favourites, toggleFavourite, consumed } = useApp()
  const [sheet, setSheet] = useState(false)
  const lang = i18n.language

  if (menuStatus !== 'ready') return <p className="splash">{t('common.loading')}</p>
  const dish = menu.find((d) => d.id === dishId)
  if (!dish) return <Navigate to="/home" replace />

  const { result, matched } = getDishSafety(dish, user)
  const name = dishName(dish, lang)
  const fav = favourites.includes(dish.id)
  const goal = user.calorieGoal
  const fits = consumed + dish.calories <= goal
  const share = Math.round((dish.calories / goal) * 100)

  const favButton = (
    <button type="button" className={`icon-btn icon-btn-float ${fav ? 'is-fav' : ''}`} aria-pressed={fav} aria-label={fav ? t('favourites.remove', { name }) : t('favourites.add', { name })} onClick={() => toggleFavourite(dish.id)}>
      <Icon src={fav ? icons.heartFilled : icons.heart} size={20} mode={fav ? 'original' : 'tint'} />
    </button>
  )

  const meta = (
    <div className="dish-meta-row t-body-sm text-secondary">
      <span><Icon src={icons.leafMeta} size={16} />{t(`category.${dish.category}`)}</span>
      <span><Icon src={icons.flame} size={16} />{t('kcal', { count: dish.calories })}</span>
      <span><Icon src={icons.clock} size={16} />{t('dish.minutes', { count: dish.prepMinutes })}</span>
    </div>
  )

  if (result === 'DANGER') {
    const alt = safeAlternative(dish, menu, user)
    const reasons = formatList(matched.map((a) => {
      const hits = matchingIngredients(dish, a)
      return hits.length ? `${t(`allergen.${a}`).toLowerCase()} (${hits.join(', ')})` : t(`allergen.${a}`).toLowerCase()
    }), i18n.language)
    return (
      <main className="dish-screen">
        <div className="dish-hero is-blocked">
          <img src={dish.image} alt="" />
          <span className="dish-hero-overlay" />
          <span className="danger-badge"><Icon src={icons.dangerSolid} size={36} /></span>
          <div className="dish-hero-controls"><BackButton className="icon-btn-float" />{favButton}</div>
          <span className="ar-pill is-off t-label"><Icon src={icons.cube} size={16} />{t('dish.arUnavailable')}</span>
        </div>
        <div className="dish-sheet is-blocked">
          <div className="stack-2">
            <div className="row-between"><h1 className="t-h2">{name}</h1></div>
            {meta}
          </div>
          <AllergenBanner result="DANGER" message={t('safety.dangerMessage', { reasons })} />
          <p className="t-body text-secondary">{t('dish.hiddenBody')}</p>
          {alt && (
            <section className="stack-3">
              <h2 className="t-h4 icon-heading"><Icon src={icons.sparkle} size={18} className="text-accent" />{t('dish.alternative')}</h2>
              <DishCard dish={alt} layout="horizontal" priceTone="neutral" favourite={favourites.includes(alt.id)} onToggleFavourite={() => toggleFavourite(alt.id)} onOpen={() => navigate(`/dish/${alt.id}`)} />
            </section>
          )}
          <div className="grow" />
          <div className="stack-2">
            <Button block variant="dark" onClick={() => navigate(-1)}>{t('dish.understand')}</Button>
            {alt && <Button block variant="ghost" onClick={() => navigate(`/dish/${alt.id}`, { replace: true })}>{t('dish.viewAlternative')}</Button>}
          </div>
        </div>
      </main>
    )
  }

  const bannerMessage = result === 'SAFE'
    ? t('safety.safeMessage')
    : result === 'UNAVAILABLE'
    ? t('safety.unavailableMessage')
    : t('safety.cautionMessage', { detail: capitalise(dish.ingredients.find((i) => /may contain|traces|shared/i.test(i)) ?? t('safety.cautionGeneric')) })

  return (
    <main className="dish-screen">
      <div className="dish-hero">
        <img src={dish.image} alt="" />
        <div className="dish-hero-controls"><BackButton className="icon-btn-float" />{favButton}</div>
        {dish.hasAR && (
          <button type="button" className="ar-pill t-label" onClick={() => navigate(`/dish/${dish.id}/ar`)}>
            <Icon src={icons.cube} size={16} />{t('dish.viewAR')}
          </button>
        )}
      </div>
      <div className="dish-sheet">
        <div className="stack-2">
          <div className="row-between align-start">
            <h1 className="t-h2">{name}</h1>
            <p className="t-h3 nowrap">{formatPrice(dish.price, lang)}</p>
          </div>
          {meta}
        </div>
        <AllergenBanner result={result} message={bannerMessage} />

        <section className="card stack-3">
          <h2 className="t-h4">{t('dish.nutrition')}</h2>
          <div className="nutrition-grid">
            <div><p className="t-h3">{formatNumber(dish.calories, lang)}</p><p className="t-caption text-secondary">kcal</p></div>
            <div><p className="t-h3">{t('dish.grams', { count: dish.protein })}</p><p className="t-caption text-secondary">{t('dish.protein')}</p></div>
            <div><p className="t-h3">{t('dish.grams', { count: dish.carbs })}</p><p className="t-caption text-secondary">{t('dish.carbs')}</p></div>
            <div><p className="t-h3">{t('dish.grams', { count: dish.fat })}</p><p className="t-caption text-secondary">{t('dish.fat')}</p></div>
          </div>
          <hr className="divider" />
          <p className={`t-label icon-heading ${fits ? '' : 'text-error'}`}>
            <Icon src={icons.flameAccent} size={16} className="text-accent" />
            {fits ? t('dish.fits', { share, goal: formatNumber(goal, lang) }) : t('dish.over', { kcal: formatNumber(consumed + dish.calories - goal, lang) })}
          </p>
          <BudgetBar consumed={consumed} adding={dish.calories} goal={goal} label={t('dish.budgetLabel')} />
          <div className="budget-legend t-caption text-secondary">
            <span>{t('dish.legendEaten', { eaten: formatNumber(consumed, lang), dish: formatNumber(dish.calories, lang) })}</span>
            <span>{t('dish.legendGoal', { goal: formatNumber(goal, lang) })}</span>
          </div>
        </section>

        <section className="card stack-2">
          <h2 className="t-h4">{t('dish.ingredients')}</h2>
          <p className="t-body text-secondary">{dish.ingredients.length ? dish.ingredients.map(capitalise).join(', ') : t('dish.noIngredients')}</p>
        </section>
      </div>
      <div className="action-bar">
        <Button variant="secondary" className="grow" onClick={() => setSheet(true)}>{t('dish.ate')}</Button>
        {dish.hasAR && <Button variant="dark" className="grow" leading={<Icon src={icons.cube} size={18} />} onClick={() => navigate(`/dish/${dish.id}/ar`)}>{t('dish.viewAR')}</Button>}
      </div>
      <IntakeSheet dish={dish} open={sheet} onClose={() => setSheet(false)} />
    </main>
  )
}
