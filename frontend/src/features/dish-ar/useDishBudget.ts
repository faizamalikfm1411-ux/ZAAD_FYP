import { useEffect, useState } from 'react'
import { useApp, useUser } from '../../app/AppState'
import { api, isLiveApi, type Dish, type IntakeEvaluateResponse } from '../../lib/api'

type Budget = { goal: number; consumed: number; after: number; left: number; added: number; fits: boolean }

export function readBudget(id: string, res: IntakeEvaluateResponse | null): Budget | null {
  if (!res || res.dishId !== id || (res.status !== 'FITS' && res.status !== 'OVER_BUDGET') ||
      typeof res.remainingAfter !== 'number' || !Number.isFinite(res.remainingAfter) ||
      !Number.isFinite(res.remaining) || !Number.isFinite(res.consumedTotal)) return null
  const goal = res.consumedTotal + res.remaining
  const added = res.remaining - res.remainingAfter
  if (goal <= 0 || added < 0) return null
  return { goal, consumed: res.consumedTotal, after: res.consumedTotal + added,
    left: res.remainingAfter, added, fits: res.status === 'FITS' }
}

export function useDishBudget(dish: Dish | undefined, active: boolean, sheetOpen: boolean) {
  const { consumed, token } = useApp()
  const user = useUser()
  const [value, setValue] = useState<{
    dish: Dish; user: typeof user; consumed: number; token: typeof token; sheetOpen: boolean; budget: Budget | null
  } | null>(null)
  useEffect(() => {
    if (!isLiveApi || !active || !dish || !token) return
    let current = true
    const save = (budget: Budget | null) => {
      if (current) setValue({ dish, user, consumed, token, sheetOpen, budget })
    }
    api.evaluateIntake(dish.id).then((r) => save(readBudget(dish.id, r))).catch(() => save(null))
    return () => { current = false }
  }, [dish, active, user, consumed, token, sheetOpen])
  if (!dish || !active) return null
  if (!isLiveApi) {
    const goal = user.calorieGoal
    const after = consumed + dish.calories
    return { consumed, goal, after, added: dish.calories, left: goal - after, fits: after <= goal }
  }
  if (!value || value.dish !== dish || value.user !== user || value.consumed !== consumed ||
      value.token !== token || value.sheetOpen !== sheetOpen) return undefined
  return value.budget
}

export type DishBudget = ReturnType<typeof useDishBudget>
