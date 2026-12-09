import rules from '../../../../shared/rules/safety-rules.json'

export type SafetyVerdict = 'SAFE' | 'CAUTION' | 'DANGER' | 'DATA_UNAVAILABLE'

export type SafetyInput = {
  ingredients?: string[]
  allergens?: string[]
  profileAllergens?: string[]
  traces?: Array<{ allergenId: string; flag: string }>
}

const normalize = (value: string) => value.normalize('NFKC').replace(/[\u064B-\u065F\u0670\u200C\u200D]/g, '').trim().toLowerCase()
const escapeRegExp = (value: string) => value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')

function containsTerm(ingredient: string, term: string) {
  const value = normalize(ingredient)
  const normalizedTerm = normalize(term)
  if (!normalizedTerm) return false
  return new RegExp(`(^|[^\\p{L}\\p{N}])${escapeRegExp(normalizedTerm)}(?=$|[^\\p{L}\\p{N}])`, 'u').test(value)
}

function matches(ingredient: string, allergen: (typeof rules.allergens)[number]) {
  const terms = [...allergen.directNames, ...allergen.hiddenNames, ...Object.values(allergen.namesUr)]
  const aliases = terms.flatMap((term) => [term, `${term}s`, `${term}es`])
  return aliases.some((alias) => containsTerm(ingredient, alias))
}

export function evaluateAllergens(input: SafetyInput): SafetyVerdict {
  if (!Array.isArray(input.ingredients) || !Array.isArray(input.profileAllergens) || input.ingredients.length === 0) return 'DATA_UNAVAILABLE'

  const profile = input.profileAllergens.map(normalize)
  const explicitDishAllergens = (input.allergens ?? []).map(normalize)
  const hasDanger = rules.allergens.some((allergen) => profile.includes(allergen.id) && (
    explicitDishAllergens.includes(allergen.id) || input.ingredients!.some((ingredient) => matches(ingredient, allergen))
  ))
  if (hasDanger) return 'DANGER'

  const relevantTrace = input.traces?.some((trace) => profile.includes(trace.allergenId) && rules.traceFlags.includes(trace.flag)) ?? false
  const possibleTrace = profile.length > 0 && input.ingredients.some((ingredient) => /may contain|traces|shared equipment|ممکنہ آمیزش|آثار/i.test(normalize(ingredient)))
  return relevantTrace || possibleTrace ? 'CAUTION' : 'SAFE'
}
