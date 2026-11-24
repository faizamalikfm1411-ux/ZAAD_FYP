// TypeScript mirror of the Python calorie engine (backend/app/health/calorie.py), S2-KF-12, FR-HLT-01 to 07.
// Pure functions: no UI, no network, no clock. State is a plain object and is never mutated.
// Viewing or evaluating a dish never changes intake. Only confirmConsumed does, and undoConsumed reverses it.
// The daily goal is mandatory: no default target is ever applied (UC-05 E1, FR-PROF-02).

// PLACEHOLDERS: same numbers as the Python engine; need supervisor / nutrition review before the demo.
// Keep both copies equal until they move into the shared rules file.
export const DIET_THRESHOLDS = {
  high_calorie_kcal: 700,
  high_fat_g: 35,
  low_protein_g: 15,
  high_sugar_g: 20,
  high_refined_carb_g: 75,
  high_sat_fat_g: 10,
} as const

export const DIET_TYPES = ['weight_loss', 'muscle_gain', 'maintenance', 'diabetic_friendly', 'heart_healthy'] as const
export type DietType = (typeof DIET_TYPES)[number]

export class IntakeError extends Error {}

export type ConsumedEntry = { confirmationId: string; dishId: string; calories: number }
export type Session = { dailyGoal: number; dietType: DietType; consumed: ConsumedEntry[] }
export type Nutrition = {
  id?: string
  calories?: unknown
  protein?: unknown
  carbs?: unknown
  fat?: unknown
  sugar?: unknown
  saturatedFat?: unknown
  ingredients?: unknown
}
export type BudgetResult = {
  status: 'FITS' | 'OVER_BUDGET' | 'UNAVAILABLE'
  reason: string | null
  remaining: number
  remainingAfter: number | null
  flags: string[]
}

function isNum(x: unknown, allowZero = true): x is number {
  return typeof x === 'number' && Number.isFinite(x) && (allowZero ? x >= 0 : x > 0)
}

export function newSession(dailyGoal: unknown, dietType: unknown): Session {
  if (!isNum(dailyGoal, false)) throw new IntakeError('daily_goal is required and must be a positive number (no default is applied)')
  if (!(DIET_TYPES as readonly unknown[]).includes(dietType)) throw new IntakeError(`unknown diet_type: ${String(dietType)}`)
  return { dailyGoal, dietType: dietType as DietType, consumed: [] }
}

export const consumedTotal = (s: Session) => s.consumed.reduce((sum, e) => sum + e.calories, 0)
export const remaining = (s: Session) => s.dailyGoal - consumedTotal(s)

function dietFlags(dietType: DietType, dish: Nutrition): string[] {
  const t = DIET_THRESHOLDS
  const flags: string[] = []
  const g = (k: keyof Nutrition): number | null => (isNum(dish[k]) ? (dish[k] as number) : null)
  const fat = g('fat'), protein = g('protein'), sugar = g('sugar'), carbs = g('carbs'), satFat = g('saturatedFat')
  if (dietType === 'weight_loss') {
    if ((dish.calories as number) >= t.high_calorie_kcal) flags.push('high_calorie')
    if (fat !== null && fat >= t.high_fat_g) flags.push('high_fat')
  } else if (dietType === 'muscle_gain') {
    if (protein !== null && protein < t.low_protein_g) flags.push('low_protein')
  } else if (dietType === 'diabetic_friendly') {
    if (sugar !== null && sugar >= t.high_sugar_g) flags.push('high_sugar')
    if (carbs !== null && carbs >= t.high_refined_carb_g) flags.push('high_carb')
  } else if (dietType === 'heart_healthy') {
    if (satFat !== null && satFat >= t.high_sat_fat_g) flags.push('high_saturated_fat')
    const ing = Array.isArray(dish.ingredients) ? dish.ingredients : []
    if (ing.some((i) => typeof i === 'string' && i.toLowerCase().includes('ghee'))) flags.push('heavy_ghee')
  }
  return flags
}

/** FR-HLT-03/04/07. Read-only. Missing calories never means FITS. */
export function evaluateDishBudget(session: Session, dish: unknown): BudgetResult {
  const rem = remaining(session)
  const d = (typeof dish === 'object' && dish !== null ? dish : null) as Nutrition | null
  if (!d || !isNum(d.calories)) {
    return { status: 'UNAVAILABLE', reason: 'missing_nutrition', remaining: rem, remainingAfter: null, flags: [] }
  }
  const after = rem - d.calories
  return { status: after < 0 ? 'OVER_BUDGET' : 'FITS', reason: null, remaining: rem, remainingAfter: after, flags: dietFlags(session.dietType, d) }
}

/** FR-HLT-06. Returns the new session and whether it was applied. A repeated confirmationId changes nothing. */
export function confirmConsumed(session: Session, dish: unknown, confirmationId: unknown): [Session, boolean] {
  if (typeof confirmationId !== 'string' || confirmationId.trim() === '') throw new IntakeError('confirmation_id is required')
  const d = (typeof dish === 'object' && dish !== null ? dish : null) as Nutrition | null
  if (!d || !isNum(d.calories) || typeof d.id !== 'string') throw new IntakeError('dish needs an id and non-negative calories')
  if (session.consumed.some((e) => e.confirmationId === confirmationId)) return [session, false]
  const entry: ConsumedEntry = { confirmationId, dishId: d.id, calories: d.calories }
  return [{ ...session, consumed: [...session.consumed, entry] }, true]
}

/** Reverse one confirmation. An unknown or already undone id changes nothing. */
export function undoConsumed(session: Session, confirmationId: string): [Session, boolean] {
  if (!session.consumed.some((e) => e.confirmationId === confirmationId)) return [session, false]
  return [{ ...session, consumed: session.consumed.filter((e) => e.confirmationId !== confirmationId) }, true]
}
