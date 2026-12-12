import { evaluateAllergens } from './allergen-engine'
import type { Dish, Profile } from '../lib/api'

export type SafetyResult = 'SAFE' | 'CAUTION' | 'DANGER'

export type DishSafety = {
  result: SafetyResult
  /** Profile allergens this dish matches (DANGER). */
  matched: string[]
}

/**
 * Checks a dish against the user's allergen profile with the shared rules engine.
 * DATA_UNAVAILABLE is treated as CAUTION (never SAFE) so missing data is never shown as safe.
 */
export function getDishSafety(dish: Dish, profile: Pick<Profile, 'allergens'>): DishSafety {
  const profileAllergens = profile.allergens
  const matched = profileAllergens.filter((allergen) =>
    evaluateAllergens({ ingredients: dish.ingredients, allergens: dish.allergens, profileAllergens: [allergen] }) === 'DANGER',
  )
  if (matched.length > 0) return { result: 'DANGER', matched }

  // A user with no allergies still sees trace warnings; the engine needs a non-empty profile.
  const verdict = evaluateAllergens({ ingredients: dish.ingredients, allergens: dish.allergens, profileAllergens: profileAllergens.length ? profileAllergens : ['__none__'] })
  if (verdict === 'SAFE') return { result: 'SAFE', matched }
  return { result: 'CAUTION', matched }
}

/** Ingredients that triggered a match, e.g. "ghee, cream" for dairy. */
export function matchingIngredients(dish: Dish, allergen: string) {
  return dish.ingredients.filter((ingredient) =>
    evaluateAllergens({ ingredients: [ingredient], profileAllergens: [allergen] }) === 'DANGER',
  )
}

/** First dish in the same category (then any category) that is SAFE for the user. */
export function safeAlternative(dish: Dish, menu: Dish[], profile: Pick<Profile, 'allergens'>) {
  const safe = menu.filter((candidate) => candidate.id !== dish.id && getDishSafety(candidate, profile).result === 'SAFE')
  return safe.find((candidate) => candidate.category === dish.category) ?? safe[0]
}
