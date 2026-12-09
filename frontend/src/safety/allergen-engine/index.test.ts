import { describe, expect, it } from 'vitest'
import { evaluateAllergens } from './index'

const safeCases = Array.from({ length: 10 }, (_, index) => ({
  name: `safe case ${index + 1}`,
  input: { ingredients: ['rice', 'chicken', `herb-${index}`], profileAllergens: ['peanuts'] },
  expected: 'SAFE',
}))

const cautionCases = Array.from({ length: 5 }, (_, index) => ({
  name: `caution case ${index + 1}`,
  input: { ingredients: ['rice', `may contain traces ${index}`], profileAllergens: ['peanuts'] },
  expected: 'CAUTION',
}))

const dangerCases = [
  ['direct allergen', ['rice', 'peanuts'], ['peanuts']],
  ['hidden groundnut', ['rice', 'groundnut'], ['peanuts']],
  ['Urdu peanut', ['چاول', 'مونگ پھلی'], ['peanuts']],
  ['hidden almond', ['rice', 'almond'], ['nuts']],
  ['Urdu cashew', ['چاول', 'کاجو'], ['nuts']],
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
  { name: 'missing ingredients', input: { profileAllergens: ['peanuts'] } },
  { name: 'missing profile', input: { ingredients: ['rice'] } },
  { name: 'empty ingredients', input: { ingredients: [], profileAllergens: ['peanuts'] } },
  { name: 'empty profile', input: { ingredients: ['rice'], profileAllergens: [] } },
  { name: 'missing both', input: {} },
].map((item) => ({ ...item, expected: 'DATA_UNAVAILABLE' }))

describe('TypeScript safety mirror', () => {
  for (const testCase of [...safeCases, ...cautionCases, ...dangerCases, ...missingCases]) {
    it(testCase.name, () => {
      expect(evaluateAllergens(testCase.input)).toBe(testCase.expected)
    })
  }
})
