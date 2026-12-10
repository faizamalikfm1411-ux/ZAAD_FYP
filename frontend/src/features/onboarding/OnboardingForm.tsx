import { useState } from 'react'
import { useTranslation } from 'react-i18next'

type Draft = { language: 'en' | 'ur'; allergens: string[]; calorieGoal: string; dietType: string }
type Props = { onComplete: () => void }

const allergens = ['peanuts', 'nuts', 'dairy', 'eggs', 'gluten']
const diets = ['halal', 'vegetarian', 'no-restriction']
const emptyDraft: Draft = { language: 'en', allergens: [], calorieGoal: '', dietType: '' }

function readDraft(): Draft {
  try {
    const saved = localStorage.getItem('zaad-onboarding-draft')
    return saved ? { ...emptyDraft, ...(JSON.parse(saved) as Partial<Draft>) } : emptyDraft
  } catch {
    return emptyDraft
  }
}

export default function OnboardingForm({ onComplete }: Props) {
  const { t, i18n } = useTranslation()
  const [step, setStep] = useState(0)
  const [draft, setDraft] = useState<Draft>(readDraft)
  const [error, setError] = useState('')

  function updateDraft(next: Partial<Draft>) {
    const updated = { ...draft, ...next }
    setDraft(updated)
    try { localStorage.setItem('zaad-onboarding-draft', JSON.stringify(updated)) } catch { /* storage unavailable */ }
  }

  function next() {
    setError('')
    if (step === 0 && !draft.language) return setError(t('onboardingLanguageRequired'))
    if (step === 1 && draft.allergens.length === 0) return setError(t('onboardingAllergenRequired'))
    if (step === 2 && (!draft.calorieGoal || Number(draft.calorieGoal) <= 0)) return setError(t('onboardingCaloriesRequired'))
    if (step === 3 && !draft.dietType) return setError(t('onboardingDietRequired'))
    if (step < 3) setStep(step + 1)
    else {
      try { localStorage.removeItem('zaad-onboarding-draft') } catch { /* storage unavailable */ }
      onComplete()
    }
  }

  function toggleAllergen(allergen: string) {
    const nextAllergens = draft.allergens.includes(allergen) ? draft.allergens.filter((item) => item !== allergen) : [...draft.allergens, allergen]
    updateDraft({ allergens: nextAllergens })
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
      {step === 1 && <div className="choice-list">{allergens.map((allergen) => <label className="check-choice" key={allergen}><input type="checkbox" checked={draft.allergens.includes(allergen)} onChange={() => toggleAllergen(allergen)} />{t(`allergens.${allergen}`)}</label>)}</div>}
      {step === 2 && <label className="onboarding-field">{t('calorieGoalLabel')}<input type="number" min="1" value={draft.calorieGoal} onChange={(event) => updateDraft({ calorieGoal: event.target.value })} placeholder="2000" /></label>}
      {step === 3 && <div className="choice-list">{diets.map((diet) => <button type="button" className={draft.dietType === diet ? 'choice selected' : 'choice'} key={diet} onClick={() => updateDraft({ dietType: diet })}>{t(`diets.${diet}`)}</button>)}</div>}
      {error && <p className="api-state error" role="alert">{error}</p>}
      <div className="onboarding-actions"><button type="button" className="device-button" disabled={step === 0} onClick={() => setStep(step - 1)}>{t('back')}</button><button type="button" className="onboarding-next" onClick={next}>{step === 3 ? t('finish') : t('next')}</button></div>
    </section>
  )
}
