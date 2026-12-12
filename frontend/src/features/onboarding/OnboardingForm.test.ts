import { describe, expect, it } from 'vitest'
import en from '../../data/en.json'
import ur from '../../data/ur.json'
import { parseOnboardingDraft, validateOnboardingStep, type OnboardingDraft } from './onboardingUtils'

const validDraft: OnboardingDraft = {
  language: 'en',
  allergens: [],
  calorieGoal: '2000',
  dietType: 'maintenance',
  noKnownAllergy: true,
}

describe('onboarding validation and saved drafts', () => {
  it('rejects a missing allergen choice', () => {
    expect(validateOnboardingStep({ ...validDraft, noKnownAllergy: false }, 1)).toBe('onboardingAllergenRequired')
  })

  it('allows the explicit no-known-allergy selection', () => {
    expect(validateOnboardingStep(validDraft, 1)).toBeUndefined()
  })

  it.each(['', 'abc', '0', '-2', '1.5'])('rejects invalid calorie goal %s', (calorieGoal) => {
    expect(validateOnboardingStep({ ...validDraft, calorieGoal }, 2)).toBe('onboardingCaloriesRequired')
  })

  it('restores a saved Urdu draft with its selections', () => {
    const saved = { ...validDraft, language: 'ur' as const, allergens: ['dairy'], noKnownAllergy: false, dietType: 'heart_healthy' }
    expect(parseOnboardingDraft(JSON.stringify(saved))).toEqual(saved)
  })

  it('returns an empty draft for invalid saved data', () => {
    expect(parseOnboardingDraft('{')).toMatchObject({ language: 'en', allergens: [], calorieGoal: '', dietType: '' })
  })

  it('has the required onboarding and allergen text in English and Urdu', () => {
    expect(en.onboardingTitles).toHaveLength(4)
    expect(ur.onboardingTitles).toHaveLength(4)
    for (const id of ['gluten', 'nuts', 'dairy', 'eggs', 'shellfish', 'soy', 'sesame', 'fish', 'sulfites', 'mustard']) {
      expect(en.allergens[id as keyof typeof en.allergens]).toBeTruthy()
      expect(ur.allergens[id as keyof typeof ur.allergens]).toBeTruthy()
    }
  })
})
