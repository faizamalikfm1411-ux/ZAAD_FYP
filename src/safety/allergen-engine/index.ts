import rules from '../../data/rules.json'

export type SafetyVerdict = 'SAFE' | 'CAUTION' | 'DANGER' | 'DATA_UNAVAILABLE'

export type SafetyInput = {
  ingredients?: string[]
  allergens?: string[]
  profileAllergens?: string[]
}

const normalize = (value: string) => value.trim().toLowerCase()

const hiddenToAllergen = new Map(
  Object.entries(rules.hiddenNames).flatMap(([allergen, aliases]) => aliases.map((alias) => [normalize(alias), allergen])),
)

function matches(ingredient: string, allergen: string) {
  const value = normalize(ingredient)
  return value === allergen || value.includes(allergen) || hiddenToAllergen.get(value) === allergen || Array.from(hiddenToAllergen.entries()).some(([alias, mapped]) => mapped === allergen && value.includes(alias))
}

export function evaluateAllergens(input: SafetyInput): SafetyVerdict {
  if (!Array.isArray(input.ingredients) || !Array.isArray(input.profileAllergens)) return 'DATA_UNAVAILABLE'
  if (input.ingredients.length === 0 || input.profileAllergens.length === 0) return 'DATA_UNAVAILABLE'

  const profile = input.profileAllergens.map(normalize)
  const explicitDishAllergens = (input.allergens ?? []).map(normalize)
  const ingredients = input.ingredients.map(normalize)
  const hasDanger = profile.some((allergen) =>
    explicitDishAllergens.includes(allergen) || ingredients.some((ingredient) => matches(ingredient, allergen)),
  )
  if (hasDanger) return 'DANGER'

  const hasTrace = ingredients.some((ingredient) => rules.traceWords.some((word) => ingredient.includes(normalize(word))))
  return hasTrace ? 'CAUTION' : 'SAFE'
}
