import type { Dish, Profile } from '../lib/api'
import { evaluateAllergens } from './allergen-engine'

export type SafetyResult = 'SAFE' | 'CAUTION' | 'DANGER' | 'DATA_UNAVAILABLE'

export function shouldMountViewer(result: SafetyResult, cautionAcknowledged: boolean) {
  return result === 'SAFE' || result === 'CAUTION' && cautionAcknowledged
}

export function getDishSafety(dish: Dish, profile: Profile): SafetyResult {
  return evaluateAllergens({
    ingredients: dish.ingredients,
    allergens: dish.allergens,
    profileAllergens: profile.allergens,
    traces: dish.traceFlags,
  })
}
