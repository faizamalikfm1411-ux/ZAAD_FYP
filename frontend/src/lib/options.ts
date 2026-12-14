import type { Category, DietType } from './api'

/** Allergens offered in the app (rules.json minus peanuts, which is folded into "nuts" in the UI copy). */
export const ALLERGENS = ['gluten', 'nuts', 'dairy', 'eggs', 'shellfish', 'soy', 'sesame', 'fish', 'sulfites', 'mustard'] as const

export const DIETS: DietType[] = ['weight-loss', 'muscle-gain', 'maintenance', 'diabetic', 'heart-healthy']

/** SRS menu categories (FR-MENU-05). */
export const CATEGORIES: Category[] = ['pakistani', 'fast-food', 'desserts']

/** "Light" filter on Home: dishes at or under this many kcal. */
export const LIGHT_KCAL = 500

export const CALORIE_PRESETS = [1800, 2000, 2400, 2800]

export const CALORIE_MIN = 1000
export const CALORIE_MAX = 5000

/** Returns an i18n error key, or undefined when the goal is valid. */
export function validateCalorieGoal(raw: string): string | undefined {
  const value = Number(raw.replace(/[,\s]/g, ''))
  if (!raw.trim()) return 'errors.goalRequired'
  if (!Number.isInteger(value) || value < CALORIE_MIN || value > CALORIE_MAX) return 'errors.goalRange'
  return undefined
}

export const parseGoal = (raw: string) => Number(raw.replace(/[,\s]/g, ''))
