import type { Dish } from './api'

const isUrdu = (lang: string) => lang.startsWith('ur')

export function formatNumber(value: number, lang: string) {
  return new Intl.NumberFormat(isUrdu(lang) ? 'ur-PK' : 'en-PK').format(value)
}

/** "Rs 1,250" in English, "1,250 روپے" in Urdu. */
export function formatPrice(value: number, lang: string) {
  return isUrdu(lang) ? `${formatNumber(value, lang)} روپے` : `Rs ${formatNumber(value, lang)}`
}

export function dishName(dish: Dish, lang: string) {
  return isUrdu(lang) ? dish.nameUr : dish.name
}

export function dishDescription(dish: Dish, lang: string) {
  return isUrdu(lang) ? dish.descriptionUr : dish.description
}

/** Localized ingredient list (SRS FR-MENU-20): shows Urdu ingredients when Urdu is active. */
export function dishIngredients(dish: Dish, lang: string) {
  if (isUrdu(lang) && dish.ingredientsUr?.length) return dish.ingredientsUr
  return dish.ingredients
}

export function formatIngredients(dish: Dish, lang: string) {
  const list = dishIngredients(dish, lang)
  return isUrdu(lang) ? list.join('، ') : list.map(capitalise).join(', ')
}

/** "nuts, dairy and mustard" — a natural list in the current language (Urdu uses اور). */
export function formatList(items: string[], lang: string) {
  try {
    return new Intl.ListFormat(lang === 'ur' ? 'ur' : 'en', { style: 'long', type: 'conjunction' }).format(items)
  } catch {
    return items.join(', ')
  }
}

export function capitalise(value: string) {
  return value.charAt(0).toUpperCase() + value.slice(1)
}

export const initials = (name: string) => name.split(/\s+/).filter(Boolean).slice(0, 2).map((p) => p[0].toUpperCase()).join('')

/** Pulls a dish id out of a ZAAD QR value: a full URL (…/dish/<id>) or a bare code. */
export function dishIdFromCode(value: string) {
  const v = value.trim()
  const match = v.match(/dish\/([\w-]+)/)
  return (match ? match[1] : v).toLowerCase()
}
