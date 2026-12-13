import rules from '../../data/rules.json'

export type SafetyVerdict = 'SAFE' | 'CAUTION' | 'DANGER' | 'DATA_UNAVAILABLE'

export type SafetyInput = {
  ingredients?: string[]
  allergens?: string[]
  profileAllergens?: string[]
}

const normalize = (value: string) => value.trim().toLowerCase()

const aliasesByAllergen = new Map<string, string[]>(
  Object.entries(rules.hiddenNames).map(([allergen, aliases]) => [
    normalize(allergen),
    aliases.map(normalize),
  ]),
)

const traceWords = rules.traceWords.map(normalize)

function isTraceStatement(ingredient: string) {
  return traceWords.some((word) => ingredient.includes(word))
}

function matches(ingredient: string, allergen: string) {
  const value = normalize(ingredient)
  if (isTraceStatement(value)) return false
  if (value === allergen || value.includes(allergen)) return true
  const aliases = aliasesByAllergen.get(allergen) ?? []
  return aliases.some((alias) => value === alias || value.includes(alias))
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

  const hasTrace = ingredients.some((ingredient) => isTraceStatement(ingredient))
  return hasTrace ? 'CAUTION' : 'SAFE'
}
