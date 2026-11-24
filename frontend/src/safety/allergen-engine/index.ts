// TypeScript mirror of the Python Allergy Guardian (backend/app/guardian/engine.py).
// Same rules file, same algorithm, same output. Every case in shared/rules/test-cases/cases.json must
// give the same status, matches, traces and reasons in both engines (NFR-ARCH-01, 02).
// Pure code: no UI, no network, no clock, no LLM (FR-ALG-08). Missing, stale or unverified data is never SAFE.
import rules from '../../data/rules.json'

export type GuardianStatus = 'SAFE' | 'CAUTION' | 'DANGER' | 'UNAVAILABLE'

export type Match = { allergenId: string; term: string; ingredient: string }
export type Trace = { allergenId: string; flag: string }

export type GuardianResult = {
  status: GuardianStatus
  blocked: boolean
  requiresStaffConfirmation: boolean
  matches: Match[]
  traces: Trace[]
  reasons: string[]
  rulesVersion: string
}

export type DishInput = {
  ingredients?: unknown
  allergens?: unknown
  dataStatus?: unknown
  traces?: unknown
}
export type ProfileInput = { allergens?: unknown }

type Rules = typeof rules
type TermEntry = { term: string; allergenId: string; pattern: RegExp }

const norm = (text: string) => text.trim().toLowerCase().replace(/\s+/g, ' ')
const escapeRegex = (text: string) => text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
const spaced = (text: string) => text.split(' ').map(escapeRegex).join('\\s+')
const cmp = (a: string, b: string) => (a < b ? -1 : a > b ? 1 : 0)
const isObject = (x: unknown): x is Record<string, unknown> => typeof x === 'object' && x !== null && !Array.isArray(x)

function buildTermIndex(r: Rules): TermEntry[] {
  const plurals = r.matching.pluralSuffixes.map(escapeRegex).join('|')
  const out: TermEntry[] = []
  for (const a of r.allergens as Array<Record<string, unknown>>) {
    const id = a.id as string
    const english = new Set<string>([...(a.hiddenNames as string[]), ...(a.directNames as string[]), (a.nameEn as string).toLowerCase()])
    const urdu = new Set<string>(Object.values((a.namesUr as Record<string, string> | undefined) ?? {}))
    if (a.nameUr) urdu.add(a.nameUr as string)
    for (const raw of english) {
      const term = norm(raw)
      out.push({ term, allergenId: id, pattern: new RegExp(`(?<![a-z0-9])${spaced(term)}(?:${plurals})?(?![a-z0-9])`) })
    }
    for (const raw of urdu) {
      // Urdu ingredient text (FR-ALG-11): whole token only, no plural rule
      const term = norm(raw)
      out.push({ term, allergenId: id, pattern: new RegExp(`(?<![\\u0600-\\u06FF])${spaced(term)}(?![\\u0600-\\u06FF])`) })
    }
  }
  out.sort((x, y) => y.term.length - x.term.length || cmp(x.term, y.term) || cmp(x.allergenId, y.allergenId))
  return out
}

const TERM_INDEX = buildTermIndex(rules)
const KNOWN = new Set(rules.allergens.map((a) => a.id))
const FLAGS = new Set<string>(rules.traceFlags)

function result(status: GuardianStatus, condition: string, matches: Match[], traces: Trace[], reasons: Set<string>): GuardianResult {
  const rule = rules.riskRules.find((x) => x.condition === condition)
  if (!rule) throw new Error(`rules file has no risk rule for ${condition}`)
  return {
    status,
    blocked: rule.blocked,
    requiresStaffConfirmation: rule.requiresStaffConfirmation,
    matches: [...matches].sort((a, b) => cmp(a.allergenId, b.allergenId) || cmp(a.term, b.term) || cmp(a.ingredient, b.ingredient)),
    traces: [...traces].sort((a, b) => cmp(a.allergenId, b.allergenId) || cmp(a.flag, b.flag)),
    reasons: [...reasons].sort(),
    rulesVersion: rules.rulesVersion,
  }
}

export function evaluateDish(dish: unknown, profile: unknown): GuardianResult {
  const reasons = new Set<string>()

  // ---- profile ----
  const profileIds: string[] = []
  if (!isObject(profile) || !Array.isArray(profile.allergens)) {
    reasons.add('no_profile')
  } else {
    for (const x of profile.allergens) {
      if (typeof x === 'string' && KNOWN.has(x)) profileIds.push(x)
      else reasons.add('unknown_allergen_id')
    }
  }

  // ---- dish ----
  const ingredients: string[] = []
  const traces: Trace[] = []
  const declaredIds = new Set<string>()
  if (!isObject(dish)) {
    reasons.add('invalid_dish_data')
  } else {
    const ing = dish.ingredients
    if (!Array.isArray(ing) || ing.length === 0) {
      reasons.add('missing_ingredients')
    } else {
      for (const i of ing) {
        if (typeof i === 'string' && norm(i)) ingredients.push(norm(i))
        else reasons.add('invalid_dish_data')
      }
    }
    let declared: unknown = 'allergens' in dish ? dish.allergens : []
    if (!Array.isArray(declared)) {
      reasons.add('invalid_dish_data')
      declared = []
    }
    for (const d of declared as unknown[]) {
      if (typeof d === 'string' && KNOWN.has(d)) declaredIds.add(d)
      else reasons.add('invalid_dish_data')
    }
    if (dish.dataStatus === 'stale') reasons.add('stale_data')
    else if (dish.dataStatus !== 'verified') reasons.add('unverified_data')
    let rawTraces: unknown = 'traces' in dish ? dish.traces : []
    if (!Array.isArray(rawTraces)) {
      reasons.add('invalid_dish_data')
      rawTraces = []
    }
    for (const t of rawTraces as unknown[]) {
      if (isObject(t) && typeof t.flag === 'string' && FLAGS.has(t.flag) && typeof t.allergenId === 'string' && KNOWN.has(t.allergenId)) {
        traces.push({ allergenId: t.allergenId, flag: t.flag })
      } else {
        reasons.add('invalid_dish_data')
      }
    }
  }

  // ---- matching (only the user's allergens) ----
  const wanted = new Set(profileIds)
  let matches: Match[] = []
  const seen = new Set<string>()
  for (const ingredient of ingredients) {
    for (const { term, allergenId, pattern } of TERM_INDEX) {
      const key = `${allergenId}\u0000${term}\u0000${ingredient}`
      if (wanted.has(allergenId) && pattern.test(ingredient) && !seen.has(key)) {
        seen.add(key)
        matches.push({ allergenId, term, ingredient })
      }
    }
  }
  for (const allergenId of [...declaredIds].filter((x) => wanted.has(x)).sort()) {
    matches.push({ allergenId, term: 'declared_tag', ingredient: '' }) // tags entered on the dish (FR-MENU-03)
  }
  // keep only the most specific term ("soy sauce", not also "soy")
  const all = matches
  matches = all.filter(
    (m) => !all.some((o) => o !== m && o.allergenId === m.allergenId && o.ingredient === m.ingredient && m.term !== o.term && o.term.includes(m.term)),
  )
  const relevantKeys = new Set(traces.filter((t) => wanted.has(t.allergenId)).map((t) => `${t.allergenId}\u0000${t.flag}`))
  const relevantTraces: Trace[] = [...relevantKeys].map((k) => {
    const [allergenId, flag] = k.split('\u0000')
    return { allergenId, flag }
  })

  // ---- verdict ----
  if (matches.length > 0) return result('DANGER', 'confirmed_match', matches, relevantTraces, reasons)
  if (reasons.size > 0) return result('UNAVAILABLE', 'data_missing_stale_or_unverified', [], relevantTraces, reasons)
  if (relevantTraces.length > 0) return result('CAUTION', 'trace_or_cross_contact_flag', [], relevantTraces, reasons)
  return result('SAFE', 'no_match_no_trace', [], [], reasons)
}
