import type { Dish, Profile } from '../lib/api'
import { evaluateAllergens } from './allergen-engine'

export type SafetyResult = 'SAFE' | 'CAUTION' | 'DANGER' | 'DATA_UNAVAILABLE'

export function shouldMountViewer(result: SafetyResult, cautionAcknowledged: boolean) {
  return result === 'SAFE' || result === 'CAUTION' && cautionAcknowledged
}

export function getDishSafety(dish: Dish, profile: Profile): SafetyResult {
  if (dish.allergens?.some(id => profile.allergens?.includes(id))) return 'DANGER'
  if (!hasIngredients(dish)) return 'DATA_UNAVAILABLE'
  return evaluateAllergens({
    ingredients: dish.ingredients,
    allergens: dish.allergens,
    profileAllergens: profile.allergens,
    traces: dish.traceFlags,
  })
}

function hasIngredients(dish: Dish) {
  return Array.isArray(dish.ingredients) && dish.ingredients.length > 0 &&
    dish.ingredients.every(item => typeof item === 'string' && item.trim().length > 0)
}

export function liveDishSafety(dish: Dish, verdict: SafetyResult): SafetyResult {
  return verdict === 'DANGER' || hasIngredients(dish) ? verdict : 'DATA_UNAVAILABLE'
}

export function findAlternative(dishes: Dish[], currentId: string, profile: Profile, remaining: number) {
  return dishes.find(dish => dish.id !== currentId && Number.isFinite(dish.calories) &&
    dish.calories > 0 && dish.calories <= remaining && getDishSafety(dish, profile) === 'SAFE')
}
