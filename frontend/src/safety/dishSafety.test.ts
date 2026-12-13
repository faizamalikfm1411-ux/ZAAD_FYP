import { describe, expect, it } from 'vitest'
import { getDishSafety } from './dishSafety'
import { recommendationReason } from '../lib/recommend'
import { mockDishes } from '../mocks/data'
import type { Dish } from '../lib/api'

const dish = (id: string) => mockDishes.find((d) => d.id === id) as Dish
const sara = { allergens: ['nuts', 'dairy'], dietType: 'maintenance' as const }

describe('getDishSafety four states', () => {
  it('returns UNAVAILABLE, never SAFE, when the restaurant gave no ingredients', () => {
    expect(getDishSafety(dish('beef-nihari'), sara).result).toBe('UNAVAILABLE')
    expect(getDishSafety(dish('beef-nihari'), { allergens: [] }).result).toBe('UNAVAILABLE')
  })

  it('lets DANGER beat UNAVAILABLE when the dish is tagged with a profile allergen', () => {
    const tagged = { ...dish('beef-nihari'), allergens: ['dairy'] }
    expect(getDishSafety(tagged, sara)).toEqual({ result: 'DANGER', matched: ['dairy'] })
  })

  it('keeps the existing SAFE / CAUTION / DANGER results', () => {
    expect(getDishSafety(dish('chicken-karahi'), sara).result).toBe('SAFE')
    expect(getDishSafety(dish('chicken-biryani'), sara).result).toBe('CAUTION')
    expect(getDishSafety(dish('chicken-malai-boti'), sara).result).toBe('DANGER')
  })
})

describe('recommendationReason', () => {
  const ctx = { user: sara, remaining: 2400, likedCategories: [] }

  it('explains light dishes with their calories', () => {
    expect(recommendationReason(dish('garden-veg-salad'), ctx)).toEqual({ key: 'light', values: { kcal: 220, left: 2180 } })
  })

  it('uses protein for a muscle-gain goal', () => {
    expect(recommendationReason(dish('grilled-chicken-bowl'), { ...ctx, user: { ...sara, dietType: 'muscle-gain' } }).key).toBe('protein')
  })

  it('mentions a category the user liked before', () => {
    expect(recommendationReason(dish('chicken-karahi'), { ...ctx, likedCategories: ['pakistani'] })).toEqual({ key: 'liked', values: { category: 'pakistani' } })
  })
})
