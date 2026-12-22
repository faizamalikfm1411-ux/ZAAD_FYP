import { useCallback, useEffect, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api, isLiveApi, type AriaDishCard, type Dish } from '../lib/api'
import { formatNumber } from '../lib/format'
import { recommendationReason } from '../lib/recommend'
import { useApp, useUser } from './AppState'
import { useTasteMemory } from './useTasteMemory'

/**
 * ARIA's picks for this user: SAFE dishes that fit today's calorie budget,
 * highest protein first for muscle gain, otherwise lightest first.
 * Home shows the first few; the "See all" page shows every one.
 */
export function usePicks() {
  const user = useUser()
  const { menu, remaining, safetyFor, token } = useApp()
  const { i18n } = useTranslation()
  const language = i18n.language
  const [server, setServer] = useState<{ user: typeof user; language: string; remaining: number; greeting?: string; cards: AriaDishCard[] | null } | null>(null)
  useEffect(() => {
    if (!isLiveApi || !token) return
    let active = true
    api.ariaProactive(language).then((res) => {
      if (active) setServer({ user, language, remaining, greeting: res?.greeting?.trim(), cards: res?.dishCards ?? null })
    })
    return () => { active = false }
  }, [user, language, token, remaining])
  return useMemo(() => {
    const reasons = new Map<string, string>()
    if (isLiveApi) {
      if (server?.user !== user || server.language !== language || server.remaining !== remaining) {
        return { picks: [], reasons, status: 'loading' }
      }
      if (!server.cards) return { picks: [], reasons, status: 'unavailable' }
      const picks: Dish[] = []
      for (const card of server.cards) {
        const dish = menu.find((d) => d.id === card.dishId)
        if (dish && safetyFor(dish)?.result === 'SAFE' && !reasons.has(dish.id)) {
          picks.push(dish)
          reasons.set(dish.id, card.reason)
        }
      }
      return { picks, reasons, greeting: server.greeting, status: 'ready' }
    }
    const picks = menu.filter((d) => safetyFor(d)?.result === 'SAFE' && d.calories <= Math.max(remaining, 0))
      .sort((a, b) => user.dietType === 'muscle-gain' ? b.protein - a.protein : a.calories - b.calories)
    return { picks, reasons, status: 'ready' }
  }, [menu, user, remaining, server, language, safetyFor])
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
