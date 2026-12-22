import { useCallback, useEffect, useState } from 'react'
import { api, isLiveApi, type AllergyCheckResponse, type Dish, type Profile } from '../lib/api'
import { getDishSafety, type DishSafety } from './dishSafety'

const unavailable: DishSafety = { result: 'UNAVAILABLE', matched: [] }

export function readGuardian(dishId: string, response: AllergyCheckResponse | null): DishSafety {
  if (response?.dishId !== dishId || !['SAFE', 'CAUTION', 'DANGER', 'UNAVAILABLE'].includes(response.status)) {
    return unavailable
  }
  return { result: response.status, matched: [...new Set((response.matches ?? []).map((m) => m.allergenId))] }
}

export function useMenuGuardian(menu: Dish[], profile: Profile | null, token: string | null) {
  const [snapshot, setSnapshot] = useState<{
    expires: number; menu: Dish[]; profile: Profile; token: string; verdicts: Map<string, DishSafety>
  } | null>(null)

  useEffect(() => {
    if (!isLiveApi || !profile || !token) return
    let generation = 0
    const ttl = 60_000
    function refresh() {
      generation++
      setSnapshot(null)
      if (profile && token && navigator.onLine !== false && !document.hidden) void check(profile, token)
    }
    async function check(currentProfile: Profile, currentToken: string) {
      const request = generation
      const expires = Date.now() + ttl
      const verdicts = new Map<string, DishSafety>()
      // Limit concurrent requests on mobile and stop queued work on a profile change.
      for (let offset = 0; request === generation && offset < menu.length; offset += 4) {
        await Promise.all(menu.slice(offset, offset + 4).map(async (dish) => {
          try {
            verdicts.set(dish.id, readGuardian(dish.id, await api.checkAllergy(dish.id)))
          } catch {
            verdicts.set(dish.id, unavailable)
          }
        }))
        if (generation === request && Date.now() < expires) setSnapshot({ expires, menu, profile: currentProfile, token: currentToken, verdicts: new Map(verdicts) })
      }
    }
    refresh()
    const timer = window.setInterval(refresh, ttl)
    window.addEventListener('offline', refresh)
    window.addEventListener('online', refresh)
    document.addEventListener('visibilitychange', refresh)
    return () => {
      generation++
      window.clearInterval(timer)
      window.removeEventListener('offline', refresh)
      window.removeEventListener('online', refresh)
      document.removeEventListener('visibilitychange', refresh)
    }
  }, [menu, profile, token])

  return useCallback((dish: Dish): DishSafety | undefined => {
    if (!isLiveApi) return profile ? getDishSafety(dish, profile) : unavailable
    if (navigator.onLine === false || (snapshot && Date.now() >= snapshot.expires)) return unavailable
    if (!snapshot || snapshot.menu !== menu || snapshot.profile !== profile || snapshot.token !== token) return undefined
    return snapshot.verdicts.get(dish.id)
  }, [menu, profile, token, snapshot])
}
