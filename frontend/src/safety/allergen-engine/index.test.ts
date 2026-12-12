import { describe, expect, it } from 'vitest'
import { evaluateAllergens } from './index'

const safeCases = Array.from({ length: 10 }, (_, index) => ({
  name: `safe case ${index + 1}`,
  input: { ingredients: ['rice', 'chicken', `herb-${index}`], profileAllergens: ['nuts'] },
  expected: 'SAFE',
}))

const cautionCases = Array.from({ length: 5 }, (_, index) => ({
  name: `caution case ${index + 1}`,
  input: { ingredients: ['rice', `may contain traces ${index}`], profileAllergens: ['nuts'] },
  expected: 'CAUTION',
}))

const dangerCases = [
  ['direct allergen', ['rice', 'peanuts'], ['nuts']],
  ['hidden groundnut', ['rice', 'groundnut'], ['nuts']],
  ['Urdu peanut', ['چاول', 'مونگ پھلی'], ['nuts']],
  ['hidden almond', ['rice', 'almond'], ['nuts']],
  ['Urdu cashew', ['چاول', 'کاجو'], ['nuts']],
  ['hidden casein', ['rice', 'casein'], ['dairy']],
  ['hidden albumin', ['rice', 'albumin'], ['eggs']],
  ['milk', ['rice', 'milk'], ['dairy']],
  ['wheat', ['wheat flour'], ['gluten']],
  ['sesame', ['tahini'], ['sesame']],
  ['explicit fish', ['rice'], ['fish'], ['fish']],
  ['ingredient match', ['mustard seed'], ['mustard']],
].map(([name, ingredients, profileAllergens, allergens]) => ({
  name: String(name),
  input: { ingredients: ingredients as string[], profileAllergens: profileAllergens as string[], allergens: allergens as string[] },
  expected: 'DANGER',
}))

const missingCases = [
  { name: 'missing ingredients', input: { profileAllergens: ['nuts'] } },
  { name: 'missing profile', input: { ingredients: ['rice'] } },
  { name: 'empty ingredients', input: { ingredients: [], profileAllergens: ['nuts'] } },
  { name: 'missing both', input: {} },
].map((item) => ({ ...item, expected: 'DATA_UNAVAILABLE' }))

describe('TypeScript safety mirror', () => {
  const noKnownAllergy = { ingredients: ['rice', 'may contain traces'], profileAllergens: [] }
  it('accepts an explicitly empty no-known-allergy profile', () => {
    expect(evaluateAllergens(noKnownAllergy)).toBe('SAFE')
  })

  for (const testCase of [...safeCases, ...cautionCases, ...dangerCases, ...missingCases]) {
    it(testCase.name, () => {
      expect(evaluateAllergens(testCase.input)).toBe(testCase.expected)
    })
  }
})
