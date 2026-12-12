export type OnboardingDraft = { language: 'en' | 'ur'; allergens: string[]; calorieGoal: string; dietType: string; noKnownAllergy: boolean }

const allergens = ['gluten', 'nuts', 'dairy', 'eggs', 'shellfish', 'soy', 'sesame', 'fish', 'sulfites', 'mustard']
const diets = ['weight_loss', 'muscle_gain', 'maintenance', 'diabetic_friendly', 'heart_healthy']
export const emptyDraft: OnboardingDraft = { language: 'en', allergens: [], calorieGoal: '', dietType: '', noKnownAllergy: false }

export function parseOnboardingDraft(value: string | null): OnboardingDraft {
  try {
    if (!value) return emptyDraft
    const saved = JSON.parse(value) as Partial<OnboardingDraft>
    if (typeof saved !== 'object' || saved === null) return emptyDraft
    const language = saved.language === 'ur' ? 'ur' : 'en'
    const selectedAllergens = Array.isArray(saved.allergens) ? saved.allergens.filter((item): item is string => typeof item === 'string' && allergens.includes(item)) : []
    return {
      language,
      allergens: saved.noKnownAllergy ? [] : selectedAllergens,
      calorieGoal: typeof saved.calorieGoal === 'string' ? saved.calorieGoal : '',
      dietType: typeof saved.dietType === 'string' && diets.includes(saved.dietType) ? saved.dietType : '',
      noKnownAllergy: saved.noKnownAllergy === true,
    }
  } catch {
    return emptyDraft
  }
}

export function validateOnboardingStep(draft: OnboardingDraft, step: number): string | undefined {
  if (step === 0 && !['en', 'ur'].includes(draft.language)) return 'onboardingLanguageRequired'
  if (step === 1 && draft.allergens.length === 0 && !draft.noKnownAllergy) return 'onboardingAllergenRequired'
  const calories = Number(draft.calorieGoal)
  if (step === 2 && (!draft.calorieGoal || !Number.isFinite(calories) || !Number.isInteger(calories) || calories <= 0)) return 'onboardingCaloriesRequired'
  if (step === 3 && !diets.includes(draft.dietType)) return 'onboardingDietRequired'
  return undefined
}
