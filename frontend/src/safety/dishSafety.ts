import type { Dish, Profile } from '../lib/api'

export type SafetyResult = 'SAFE' | 'CAUTION' | 'DANGER'

export function getDishSafety(dish: Dish, profile: Profile): SafetyResult {
  const profileAllergens = new Set(profile.allergens.map((item) => item.toLowerCase()))
  const dishAllergens = dish.allergens.map((item) => item.toLowerCase())
  if (dishAllergens.some((item) => profileAllergens.has(item))) return 'DANGER'
  if (dishAllergens.length > 0) return 'CAUTION'
  return 'SAFE'
}
