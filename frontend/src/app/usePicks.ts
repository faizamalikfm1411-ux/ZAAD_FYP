import { useCallback, useMemo } from 'react'
import { useTranslation } from 'react-i18next'
import type { Dish } from '../lib/api'
import { formatNumber } from '../lib/format'
import { recommendationReason } from '../lib/recommend'
import { getDishSafety } from '../safety/dishSafety'
import { useApp, useUser } from './AppState'
import { useTasteMemory } from './useTasteMemory'

/**
 * ARIA's picks for this user: SAFE dishes that fit today's calorie budget,
 * highest protein first for muscle gain, otherwise lightest first.
 * Home shows the first few; the "See all" page shows every one.
 */
export function usePicks() {
  const user = useUser()
  const { menu, remaining } = useApp()
  return useMemo(
    () => menu
      .filter((d) => getDishSafety(d, user).result === 'SAFE' && d.calories <= Math.max(remaining, 0))
      .sort((a, b) => (user.dietType === 'muscle-gain' ? b.protein - a.protein : a.calories - b.calories)),
    [menu, user, remaining],
  )
}

/** The one-line, translated reason a dish was picked (FR-REC-09). */
export function useReasonText() {
  const { t, i18n } = useTranslation()
  const user = useUser()
  const { remaining } = useApp()
  const taste = useTasteMemory()
  const lang = i18n.language
  return useCallback((d: Dish, question?: string) => {
    const r = recommendationReason(d, { user, remaining, likedCategories: taste.categories, question })
    const values = r.key === 'liked'
      ? { category: t(`category.${r.values.category}`) }
      : { ...r.values, kcal: formatNumber(Number(r.values.kcal ?? 0), lang), left: formatNumber(Number(r.values.left ?? 0), lang) }
    return t(`aria.reason.${r.key}`, values)
  }, [t, lang, user, remaining, taste.categories])
}
