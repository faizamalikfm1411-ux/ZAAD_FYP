import { live } from '../../lib/live'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { emptyDraft, parseOnboardingDraft, validateOnboardingStep, type OnboardingDraft } from './onboardingUtils'

type Props = { onComplete: (draft: OnboardingDraft) => Promise<void> }

const allergens = ['gluten', 'nuts', 'dairy', 'eggs', 'shellfish', 'soy', 'sesame', 'fish', 'sulfites', 'mustard']
const diets = ['weight_loss', 'muscle_gain', 'maintenance', 'diabetic_friendly', 'heart_healthy']

function readDraft(): OnboardingDraft {
  if (live) return emptyDraft
  try { return parseOnboardingDraft(localStorage.getItem('zaad-onboarding-draft')) } catch { return emptyDraft }
}

export default function OnboardingForm({ onComplete }: Props) {
  const { t, i18n } = useTranslation()
  const [step, setStep] = useState(0)
  const [draft, setDraft] = useState<OnboardingDraft>(readDraft)
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)

  function updateDraft(next: Partial<OnboardingDraft>) {
    const updated = { ...draft, ...next }
    setDraft(updated)
    try { if (!live) localStorage.setItem('zaad-onboarding-draft', JSON.stringify(updated)) } catch { /* storage unavailable */ }
  }

  function next() {
    setError('')
    const validationError = validateOnboardingStep(draft, step)
    if (validationError) return setError(t(validationError))
    if (step < 3) setStep(step + 1)
    else void submit()
  }

  async function submit() {
    setSaving(true)
    try {
      await onComplete(draft)
      try { if (!live) localStorage.removeItem('zaad-onboarding-draft') } catch { /* storage unavailable */ }
    } catch {
      setError(t('onboardingSaveFailed'))
    } finally {
      setSaving(false)
    }
  }

  function toggleAllergen(allergen: string) {
    const nextAllergens = draft.allergens.includes(allergen) ? draft.allergens.filter((item) => item !== allergen) : [...draft.allergens, allergen]
    updateDraft({ allergens: nextAllergens, noKnownAllergy: false })
  }

  return (
    <section className="onboarding" aria-labelledby="onboarding-title">
      <div className="onboarding-progress">{t('onboardingStep', { current: step + 1, total: 4 })}</div>
      <h2 id="onboarding-title">{t(`onboardingTitles.${step}`)}</h2>
      {step === 0 && (
        <div className="choice-list">
          {(['en', 'ur'] as const).map((language) => <button type="button" className={draft.language === language ? 'choice selected' : 'choice'} key={language} onClick={() => { updateDraft({ language }); void i18n.changeLanguage(language) }}>{t(`languages.${language}`)}</button>)}
        </div>
      )}
      {step === 1 && <div className="choice-list">
        <label className="check-choice"><input type="checkbox" checked={draft.noKnownAllergy} onChange={(event) => updateDraft({ noKnownAllergy: event.target.checked, allergens: event.target.checked ? [] : draft.allergens })} />{t('noKnownAllergy')}</label>
        {allergens.map((allergen) => <label className="check-choice" key={allergen}><input type="checkbox" checked={draft.allergens.includes(allergen)} onChange={() => toggleAllergen(allergen)} />{t(`allergens.${allergen}`)}</label>)}
      </div>}
      {step === 2 && <label className="onboarding-field">{t('calorieGoalLabel')}<input type="number" min="1" step="1" value={draft.calorieGoal} onChange={(event) => updateDraft({ calorieGoal: event.target.value })} placeholder="2000" /></label>}
      {step === 3 && <div className="choice-list">{diets.map((diet) => <button type="button" className={draft.dietType === diet ? 'choice selected' : 'choice'} key={diet} onClick={() => updateDraft({ dietType: diet })}>{t(`diets.${diet}`)}</button>)}</div>}
      {error && <p className="api-state error" role="alert">{error}</p>}
      <div className="onboarding-actions"><button type="button" className="device-button" disabled={step === 0 || saving} onClick={() => setStep(step - 1)}>{t('back')}</button><button type="button" className="onboarding-next" disabled={saving} onClick={next}>{saving ? t('saving') : step === 3 ? t('finish') : t('next')}</button></div>
    </section>
  )
}
