import { Link, useNavigate } from 'react-router'
import { useTranslation } from 'react-i18next'
import Button from '../../ui/Button'
import DishCard from '../../ui/DishCard'
import Icon from '../../ui/Icon'
import { icons } from '../../ui/icons'
import { Tag } from '../../ui/Controls'
import { useApp, useUser } from '../../app/AppState'
import { useTasteMemory } from '../../app/useTasteMemory'
import { formatList, formatNumber } from '../../lib/format'
import { getDishSafety } from '../../safety/dishSafety'

/**
 * 14 Greeting — shown after sign-in and after onboarding.
 * "Last time you loved" comes from the same taste memory as Profile, so the two always agree.
 * A first-time user (empty taste memory) gets the welcome variant with no last-loved dish.
 */
export default function GreetingScreen() {
  const { t, i18n } = useTranslation()
  const navigate = useNavigate()
  const user = useUser()
  const { favourites, toggleFavourite, remaining } = useApp()
  const taste = useTasteMemory()
  const firstName = user.name.split(' ')[0]
  const lastLoved = taste.dishes.find((d) => getDishSafety(d, user).result !== 'DANGER')
  const firstTime = taste.isEmpty
  const allergenNames = user.allergens.map((a) => t(`allergen.${a}`).toLowerCase())

  return (
    <main className="screen greeting">
      <section className="greeting-hero">
        <span className="greeting-avatar"><Icon src={icons.sparkleDark} size={28} /></span>
        <h1 className="t-h1">{t(firstTime ? 'greeting.firstTitle' : 'greeting.title', { name: firstName })}</h1>
        <p className="t-body">
          {allergenNames.length
            ? t(firstTime ? 'greeting.firstBodyAllergens' : 'greeting.body', { kcal: formatNumber(remaining, i18n.language), allergens: formatList(allergenNames, i18n.language) })
            : t(firstTime ? 'greeting.firstBody' : 'greeting.bodyNoAllergens', { kcal: formatNumber(remaining, i18n.language) })}
        </p>
      </section>
      <div className="screen-pad stack-3 greeting-body">
        <section className="card stack-3">
          <div className="row-between">
            <h2 className="t-h4">{t('greeting.yourProfile')}</h2>
            <Link className="link t-label" to="/profile/edit">{t('common.edit')}</Link>
          </div>
          <div className="kv-row">
            <Icon src={icons.shield} size={18} className="text-tertiary" />
            <span className="t-body text-secondary grow">{t('profile.allergens')}</span>
            <span className="tag-row">
              {user.allergens.length ? user.allergens.map((a) => <Tag key={a} tone="error">{t(`allergen.${a}`)}</Tag>) : <span className="t-label">{t('profile.none')}</span>}
            </span>
          </div>
          <div className="kv-row">
            <Icon src={icons.flame} size={18} className="text-tertiary" />
            <span className="t-body text-secondary grow">{t('greeting.dailyGoal')}</span>
            <span className="t-label">{t('kcal', { count: user.calorieGoal })} · {t(`diet.${user.dietType}.title`)}</span>
          </div>
          <div className="kv-row">
            <Icon src={icons.globe} size={18} className="text-tertiary" />
            <span className="t-body text-secondary grow">{t('settings.language')}</span>
            <span className="t-label">{i18n.language === 'ur' ? 'اردو' : 'English'}</span>
          </div>
        </section>
        {lastLoved && (
          <section className="card stack-3">
            <h2 className="t-h4 icon-heading"><Icon src={icons.sparkle} size={18} className="text-accent" />{t('greeting.lastLoved')}</h2>
            <DishCard
              dish={lastLoved}
              layout="horizontal"
              status={getDishSafety(lastLoved, user).result}
              favourite={favourites.includes(lastLoved.id)}
              onToggleFavourite={() => toggleFavourite(lastLoved.id)}
              onOpen={() => navigate(`/dish/${lastLoved.id}`)}
            />
          </section>
        )}
        <div className="grow" />
        <Button block onClick={() => navigate('/home', { replace: true })}>{t('onboarding.showMenu')}</Button>
        <Button block variant="secondary" onClick={() => navigate('/aria')}>{t('greeting.askAria')}</Button>
      </div>
    </main>
  )
}
