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
import { useDishBudget } from './useDishBudget'
import { useApp } from '../../app/AppState'
import { capitalise, dishIngredients, dishName, formatIngredients, formatList, formatNumber, formatPrice } from '../../lib/format'
import { matchingIngredients } from '../../safety/dishSafety'

/** 05/06 Dish detail — SAFE and CAUTION show nutrition and actions; DANGER blocks the dish; CAUTION requires acknowledgement (NFR-UI-09). */
export default function DishDetailScreen() {
  const { dishId } = useParams()
  const { t, i18n } = useTranslation()
  const navigate = useNavigate()
  const { menu, menuStatus, safetyFor, reloadMenu, favourites, toggleFavourite } = useApp()
  const [sheet, setSheet] = useState(false)
  const [ackDishId, setAckDishId] = useState<string | null>(null)
  const lang = i18n.language
  const cautionAcknowledged = Boolean(dishId && ackDishId === dishId)

  const dish = menu.find((d) => d.id === dishId)
  const verdict = dish && safetyFor(dish)
  const budget = useDishBudget(dish, verdict?.result === 'SAFE' || verdict?.result === 'CAUTION', sheet)
  if (menuStatus === 'error') return <Button onClick={reloadMenu}>{t('common.retry')}</Button>
  if (menuStatus !== 'ready') return <p className="splash">{t('common.loading')}</p>
  if (!dish) return <Navigate to="/home" replace />
  if (!verdict) return <p className="splash" role="status">{t('common.loading')}</p>
  const { result, matched } = verdict
  const canOpenActions = result === 'SAFE' || (result === 'CAUTION' && cautionAcknowledged)
  const name = dishName(dish, lang)
  const fav = favourites.includes(dish.id)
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
    const eligible = menu.filter((item) => item.id !== dish.id && safetyFor(item)?.result === 'SAFE')
    const alt = eligible.find((item) => item.category === dish.category) ?? eligible[0]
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

  const localizedIngredients = dishIngredients(dish, lang)
  const cautionDetail = lang.startsWith('ur')
    ? localizedIngredients.find((i) => /آثار|مشترکہ|آمیزش/.test(i)) ?? t('safety.cautionGeneric')
    : capitalise(dish.ingredients.find((i) => /may contain|traces|shared/i.test(i)) ?? t('safety.cautionGeneric'))
  const bannerMessage = result === 'SAFE'
    ? t('safety.safeMessage')
    : result === 'UNAVAILABLE'
    ? t('safety.unavailableMessage')
    : t('safety.cautionMessage', { detail: cautionDetail })

  return (
    <main className="dish-screen">
      <div className="dish-hero">
        <img src={dish.image} alt="" />
        <div className="dish-hero-controls"><BackButton className="icon-btn-float" />{favButton}</div>
        {dish.hasAR && canOpenActions && (
          <button type="button" className="ar-pill t-label" onClick={() => navigate(`/dish/${dish.id}/ar`, { state: { cautionAcknowledged } })}>
            <Icon src={icons.cube} size={16} />{t('dish.viewAR')}
          </button>
        )}
        {dish.hasAR && !canOpenActions && (
          <span className="ar-pill is-off t-label"><Icon src={icons.cube} size={16} />{t('dish.arUnavailable')}</span>
        )}
      </div>
      <div className="dish-sheet">
        <div className="stack-2">
          <div className="row-between align-start">
            <h1 className="t-h2">{name}</h1>
            {dish.price > 0 && <p className="t-h3 nowrap">{formatPrice(dish.price, lang)}</p>}
          </div>
          {meta}
        </div>
        <AllergenBanner result={result} message={bannerMessage} />
        {result === 'UNAVAILABLE' && <Button variant="ghost" onClick={reloadMenu}>{t('common.retry')}</Button>}
        {result === 'CAUTION' && !cautionAcknowledged && (
          <div className="card stack-2" role="region" aria-label={t('safety.CAUTION')}>
            <p className="t-body-sm text-secondary">{t('dish.cautionAckPrompt')}</p>
            <Button variant="dark" onClick={() => setAckDishId(dish.id)}>{t('dish.understand')}</Button>
          </div>
        )}

        <section className="card stack-3">
          <h2 className="t-h4">{t('dish.nutrition')}</h2>
          <div className="nutrition-grid">
            <div><p className="t-h3">{formatNumber(dish.calories, lang)}</p><p className="t-caption text-secondary">kcal</p></div>
            <div><p className="t-h3">{t('dish.grams', { count: dish.protein })}</p><p className="t-caption text-secondary">{t('dish.protein')}</p></div>
            <div><p className="t-h3">{t('dish.grams', { count: dish.carbs })}</p><p className="t-caption text-secondary">{t('dish.carbs')}</p></div>
            <div><p className="t-h3">{t('dish.grams', { count: dish.fat })}</p><p className="t-caption text-secondary">{t('dish.fat')}</p></div>
          </div>
          <hr className="divider" />
        {budget ? <>
          <p className={`t-label icon-heading ${budget.fits ? '' : 'text-error'}`}>
            <Icon src={icons.flameAccent} size={16} className="text-accent" />
            {budget.fits ? t('dish.fits', { share: Math.round(budget.added / budget.goal * 100), goal: formatNumber(budget.goal, lang) }) : t('dish.over', { kcal: formatNumber(-budget.left, lang) })}
          </p>
          <BudgetBar consumed={budget.consumed} adding={budget.added} goal={budget.goal} label={t('dish.budgetLabel')} />
          <div className="budget-legend t-caption text-secondary">
            <span>{t('dish.legendEaten', { eaten: formatNumber(budget.consumed, lang), dish: formatNumber(budget.added, lang) })}</span>
            <span>{t('dish.legendGoal', { goal: formatNumber(budget.goal, lang) })}</span>
          </div>
        </> : <p role="status">{t(budget === undefined ? 'common.loading' : 'intake.unavailable')}</p>}
        </section>

        <section className="card stack-2">
          <h2 className="t-h4">{t('dish.ingredients')}</h2>
          <p className="t-body text-secondary">{localizedIngredients.length ? formatIngredients(dish, lang) : t('dish.noIngredients')}</p>
        </section>
      </div>
      <div className="action-bar">
        {result === 'UNAVAILABLE' ? (
          <Button variant="dark" className="grow" onClick={() => navigate('/home')}>{t('dish.findAnother')}</Button>
        ) : (
          <>
            <Button variant="secondary" className="grow" disabled={!canOpenActions} onClick={() => setSheet(true)}>{t('dish.ate')}</Button>
            {dish.hasAR && (
              <Button variant="dark" className="grow" disabled={!canOpenActions} leading={<Icon src={icons.cube} size={18} />} onClick={() => navigate(`/dish/${dish.id}/ar`, { state: { cautionAcknowledged } })}>
                {t('dish.viewAR')}
              </Button>
            )}
          </>
        )}
      </div>
      <IntakeSheet key={dish.id} dish={dish} budget={budget} open={sheet && canOpenActions} onClose={() => setSheet(false)} />
    </main>
  )
}
