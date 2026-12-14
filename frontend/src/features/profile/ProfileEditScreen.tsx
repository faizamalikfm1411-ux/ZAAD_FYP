import { useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router'
import { useTranslation } from 'react-i18next'
import Button from '../../ui/Button'
import Chip from '../../ui/Chip'
import InputField from '../../ui/InputField'
import { Segmented, TopBar } from '../../ui/Controls'
import { useApp, useUser } from '../../app/AppState'
import { ALLERGENS, CALORIE_MAX, CALORIE_MIN, DIETS, parseGoal, validateCalorieGoal } from '../../lib/options'
import { formatNumber, initials } from '../../lib/format'
import type { DietType } from '../../lib/api'

/** 15 / 15b Profile edit (with goal validation). */
export default function ProfileEditScreen() {
  const { t, i18n } = useTranslation()
  const navigate = useNavigate()
  const user = useUser()
  const { updateProfile } = useApp()
  const [name, setName] = useState(user.name)
  const [allergens, setAllergens] = useState(user.allergens)
  const [goal, setGoal] = useState(formatNumber(user.calorieGoal, 'en'))
  const [diet, setDiet] = useState<DietType>(user.dietType)
  const [lang, setLang] = useState<'en' | 'ur'>(i18n.language === 'ur' ? 'ur' : 'en')
  const [submitted, setSubmitted] = useState(false)
  const [busy, setBusy] = useState(false)

  const goalError = validateCalorieGoal(goal)
  const nameError = name.trim() ? undefined : 'errors.name'

  const save = async (e: FormEvent) => {
    e.preventDefault()
    setSubmitted(true)
    if (goalError || nameError) return
    setBusy(true)
    try {
      await updateProfile({ name: name.trim(), allergens, calorieGoal: parseGoal(goal), dietType: diet, language: lang })
      await i18n.changeLanguage(lang)
      navigate('/profile')
    } finally {
      setBusy(false)
    }
  }

  const toggle = (id: string) => setAllergens((s) => (s.includes(id) ? s.filter((x) => x !== id) : [...s, id]))

  return (
    <form className="screen edit-screen" onSubmit={save} noValidate>
      <div className="screen-pad stack-4 grow">
        <TopBar title={t('profile.edit')} to="/profile" />
        <div className="profile-header">
          <span className="avatar avatar-lg t-h3">{initials(name || user.name)}</span>
          <div>
            <p className="t-h4">{name || user.name}</p>
            <p className="t-body-sm text-secondary">{user.email}</p>
          </div>
        </div>
        <InputField label={t('auth.fullName')} showRequired autoComplete="name" value={name} onChange={(e) => setName(e.target.value)} error={submitted && nameError ? t(nameError) : undefined} />
        <fieldset className="stack-2 plain-fieldset">
          <legend className="t-label">{t('profile.allergens')}</legend>
          <div className="chip-wrap">
            {ALLERGENS.map((id) => <Chip key={id} selected={allergens.includes(id)} onClick={() => toggle(id)}>{t(`allergen.${id}`)}</Chip>)}
          </div>
        </fieldset>
        <InputField
          label={t('profile.goalLabel')}
          showRequired
          inputMode="numeric"
          value={goal}
          onChange={(e) => setGoal(e.target.value)}
          error={(submitted || goal !== formatNumber(user.calorieGoal, 'en')) && goalError ? t(goalError, { min: CALORIE_MIN, max: CALORIE_MAX }) : undefined}
          helper={t('profile.goalHelper', { min: formatNumber(CALORIE_MIN, i18n.language), max: formatNumber(CALORIE_MAX, i18n.language) })}
        />
        <div className="field">
          <label htmlFor="diet" className="field-label t-label">{t('profile.dietType')}<span className="field-required" aria-hidden="true">*</span></label>
          <div className="field-box select-box">
            <select id="diet" className="field-input t-body" value={diet} onChange={(e) => setDiet(e.target.value as DietType)}>
              {DIETS.map((d) => <option key={d} value={d}>{t(`diet.${d}.title`)}</option>)}
            </select>
          </div>
        </div>
        <div className="stack-2">
          <p className="t-label">{t('settings.language')}</p>
          <Segmented label={t('settings.language')} value={lang} onChange={setLang} options={[{ value: 'en', label: 'English', lang: 'en' }, { value: 'ur', label: 'اردو', lang: 'ur' }]} />
        </div>
      </div>
      <div className="action-bar">
        <Button variant="secondary" className="grow" onClick={() => navigate('/profile')}>{t('common.cancel')}</Button>
        <Button type="submit" className="grow" disabled={busy}>{t('profile.save')}</Button>
      </div>
    </form>
  )
}
