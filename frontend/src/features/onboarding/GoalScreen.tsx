import { useState } from 'react'
import { useNavigate } from 'react-router'
import { useTranslation } from 'react-i18next'
import Button from '../../ui/Button'
import Chip from '../../ui/Chip'
import InputField from '../../ui/InputField'
import { StepBar } from '../../ui/Controls'
import DietList from './DietList'
import { useApp, useUser } from '../../app/AppState'
import { CALORIE_PRESETS, CALORIE_MIN, CALORIE_MAX, parseGoal, validateCalorieGoal } from '../../lib/options'
import { formatNumber } from '../../lib/format'
import type { DietType } from '../../lib/api'

/** 03 Goal & diet (step 2/3). Finishing it completes the profile. */
export default function GoalScreen() {
  const { t, i18n } = useTranslation()
  const navigate = useNavigate()
  const user = useUser()
  const { updateProfile } = useApp()
  const [goal, setGoal] = useState(formatNumber(user.calorieGoal || 2400, 'en'))
  const [diet, setDiet] = useState<DietType>(user.dietType || 'maintenance')
  const [touched, setTouched] = useState(false)
  const [saving, setSaving] = useState(false)
  const errorKey = validateCalorieGoal(goal)

  const finish = async () => {
    setTouched(true)
    if (errorKey) return
    setSaving(true)
    try {
      await updateProfile({ calorieGoal: parseGoal(goal), dietType: diet, language: i18n.language, profileComplete: true })
      navigate('/greeting', { replace: true })
    } finally {
      setSaving(false)
    }
  }

  return (
    <main className="screen screen-pad">
      <StepBar step={2} back="/onboarding/allergens" />
      <div className="stack-2">
        <h1 className="t-h1">{t('onboarding.goalTitle')}</h1>
        <p className="t-body text-secondary">{t('onboarding.goalBody')}</p>
      </div>
      <div className="stack-3">
        <InputField
          label={t('profile.goalLabel')}
          showRequired
          inputMode="numeric"
          value={goal}
          onChange={(e) => setGoal(e.target.value)}
          onBlur={() => setTouched(true)}
          error={touched && errorKey ? t(errorKey, { min: CALORIE_MIN, max: CALORIE_MAX }) : undefined}
        />
        <div className="chip-wrap">
          {CALORIE_PRESETS.map((preset) => (
            <Chip key={preset} selected={parseGoal(goal) === preset} onClick={() => setGoal(formatNumber(preset, 'en'))}>
              {formatNumber(preset, i18n.language)}
            </Chip>
          ))}
        </div>
      </div>
      <div className="stack-3">
        <h2 className="t-h4">{t('profile.dietType')}</h2>
        <DietList value={diet} onChange={setDiet} />
      </div>
      <div className="grow" />
      <Button block disabled={saving} onClick={finish}>{t('onboarding.showMenu')}</Button>
    </main>
  )
}
