import { evaluateAllergens } from './allergen-engine'
import type { Dish, Profile } from '../lib/api'

/** The four Guardian states the UI shows. UNAVAILABLE means "we can't check this dish" and is never SAFE. */
export type SafetyResult = 'SAFE' | 'CAUTION' | 'DANGER' | 'UNAVAILABLE'

export type DishSafety = {
  result: SafetyResult
  /** Profile allergens this dish matches (DANGER). */
  matched: string[]
}

/**
 * Checks a dish against the user's allergen profile with the shared rules engine.
 * Order: DANGER beats everything, then UNAVAILABLE (missing ingredient data), then CAUTION, then SAFE.
 */
export function getDishSafety(dish: Dish, profile: Pick<Profile, 'allergens'>): DishSafety {
  const profileAllergens = profile.allergens
  const tagged = profileAllergens.filter((allergen) => (dish.allergens ?? []).includes(allergen))
  const matched = profileAllergens.filter((allergen) =>
    tagged.includes(allergen) ||
    evaluateAllergens({ ingredients: dish.ingredients, allergens: dish.allergens, profileAllergens: [allergen] }) === 'DANGER',
  )
  if (matched.length > 0) return { result: 'DANGER', matched }

  // A user with no allergies still sees trace warnings; the engine needs a non-empty profile.
  const verdict = evaluateAllergens({ ingredients: dish.ingredients, allergens: dish.allergens, profileAllergens: profileAllergens.length ? profileAllergens : ['__none__'] })
  if (verdict === 'DATA_UNAVAILABLE') return { result: 'UNAVAILABLE', matched }
  if (verdict === 'CAUTION' || (dish.traceFlags && dish.traceFlags.length > 0)) return { result: 'CAUTION', matched }
  return { result: 'SAFE', matched }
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
