import type { Category, Dish, Profile } from './api'
import { LIGHT_KCAL } from './options'
import { getDishSafety } from '../safety/dishSafety'

/** An i18n key under aria.reason plus its values, so the reason shows in English or Urdu (FR-REC-09). */
export type Reason = { key: 'protein' | 'light' | 'fits' | 'liked' | 'spicy' | 'noAllergens'; values: Record<string, string | number> }

type Context = {
  user: Pick<Profile, 'allergens' | 'dietType'>
  remaining: number
  likedCategories: Category[]
  question?: string
}

const wantsLight = (q = '') => /light|low|calorie|halka|ہلک|کم/i.test(q)
const wantsSpicy = (q = '') => /spicy|teekha|تیکھ|مرچ/i.test(q)
const hasChilli = (dish: Dish) => dish.ingredients.some((i) => /chilli|chili/i.test(i))

/** The one short reason shown on a recommendation card. Built from data, never from AI text. */
export function recommendationReason(dish: Dish, ctx: Context): Reason {
  const left = Math.max(ctx.remaining - dish.calories, 0)
  if (wantsSpicy(ctx.question) && hasChilli(dish)) return { key: 'spicy', values: {} }
  if (ctx.user.dietType === 'muscle-gain' && dish.protein >= 30) return { key: 'protein', values: { g: dish.protein } }
  if (wantsLight(ctx.question) || dish.calories <= LIGHT_KCAL) return { key: 'light', values: { kcal: dish.calories, left } }
  if (ctx.likedCategories.includes(dish.category)) return { key: 'liked', values: { category: dish.category } }
  if (dish.calories <= ctx.remaining) return { key: 'fits', values: { kcal: dish.calories, left: ctx.remaining } }
  return { key: 'noAllergens', values: {} }
}

/** Fallback picks made on the device when the ARIA service can't be reached: SAFE dishes that fit today's budget. */
export function localPicks(menu: Dish[], ctx: Context, count = 2): Dish[] {
  const safe = menu.filter((d) => getDishSafety(d, ctx.user).result === 'SAFE' && d.calories <= Math.max(ctx.remaining, 0))
  let picks = safe
  if (wantsSpicy(ctx.question)) picks = safe.filter(hasChilli)
  else if (wantsLight(ctx.question)) picks = [...safe].sort((a, b) => a.calories - b.calories)
  else if (ctx.user.dietType === 'muscle-gain') picks = [...safe].sort((a, b) => b.protein - a.protein)
  else picks = [...safe].sort((a, b) => Number(ctx.likedCategories.includes(b.category)) - Number(ctx.likedCategories.includes(a.category)))
  return picks.slice(0, count)
}
