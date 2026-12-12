import { Link } from 'react-router'
import { useTranslation } from 'react-i18next'
import Icon from '../../ui/Icon'
import { icons } from '../../ui/icons'
import { BudgetBar, Tag } from '../../ui/Controls'
import { useApp, useUser } from '../../app/AppState'
import { useTasteMemory } from '../../app/useTasteMemory'
import { dishName, formatNumber, initials } from '../../lib/format'

/** 12 Profile — today's intake, allergens and taste fingerprint. */
export default function ProfileScreen() {
  const { t, i18n } = useTranslation()
  const user = useUser()
  const { intake, consumed, remaining, menu } = useApp()
  const taste = useTasteMemory()
  const lang = i18n.language


  return (
    <div className="screen-pad stack-4">
      <header className="profile-header">
        <span className="avatar avatar-lg t-h3">{initials(user.name)}</span>
        <div className="grow">
          <h1 className="t-h2">{user.name}</h1>
          <p className="t-body-sm text-secondary">{user.email}</p>
        </div>
        <Link to="/profile/edit" className="icon-btn" aria-label={t('profile.edit')}><Icon src={icons.edit} size={20} /></Link>
      </header>

      <section className="card stack-3">
        <div className="row-between">
          <h2 className="t-h4">{t('profile.todayIntake')}</h2>
          <span className="t-label-sm text-secondary">{t(`diet.${user.dietType}.title`)}</span>
        </div>
        <p className="big-number"><span className="t-display">{formatNumber(consumed, lang)}</span> <span className="t-body text-secondary">/ {t('kcal', { count: user.calorieGoal })}</span></p>
        <BudgetBar consumed={consumed} goal={user.calorieGoal} label={t('dish.budgetLabel')} />
        <div className="budget-legend t-caption">
          <span className="text-secondary">{t('profile.confirmed', { count: intake.entries.length })}</span>
          <span className={remaining >= 0 ? 'text-success' : 'text-error'}>
            {remaining >= 0 ? t('home.kcalLeft', { kcal: formatNumber(remaining, lang) }) : t('home.kcalOver', { kcal: formatNumber(-remaining, lang) })}
          </span>
        </div>
        {intake.entries.map((e) => {
          const d = menu.find((x) => x.id === e.dishId)
          return (
            <div key={e.id} className="confirmed-row">
              <span className="icon-heading t-body-sm"><Icon src={icons.checkSuccess} size={16} className="text-success" />{d ? dishName(d, lang) : e.dishId}</span>
              <span className="t-label-sm text-secondary">{t('kcal', { count: e.calories })}</span>
            </div>
          )
        })}
      </section>

      <section className="card stack-2">
        <div className="row-between">
          <h2 className="t-h4">{t('profile.myAllergens')}</h2>
          <Link to="/profile/edit" className="link t-label">{t('common.edit')}</Link>
        </div>
        <div className="tag-row">
          {user.allergens.length ? user.allergens.map((a) => <Tag key={a} tone="error">{t(`allergen.${a}`)}</Tag>) : <p className="t-body-sm text-secondary">{t('profile.noAllergens')}</p>}
        </div>
      </section>

      <section className="card stack-2">
        <h2 className="t-h4">{t('profile.taste')}</h2>
        {taste.isEmpty ? <p className="t-body-sm text-secondary">{t('profile.tasteEmpty')}</p> : (
          <>
            <p className="t-label-sm text-secondary">{t('profile.tasteCategories')}</p>
            <div className="tag-row">{taste.categories.map((c) => <Tag key={c}>{t(`category.${c}`)}</Tag>)}</div>
            <p className="t-label-sm text-secondary">{t('profile.tasteDishes')}</p>
            <div className="tag-row">{taste.dishes.slice(0, 6).map((d) => <Tag key={d.id}>{dishName(d, lang)}</Tag>)}</div>
          </>
        )}
      </section>
    </div>
  )
}
