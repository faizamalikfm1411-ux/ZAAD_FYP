import { live, liveApi } from './live'

export type DailyIntake = {
  dailyGoal: number
  consumedTotal: number
  remaining: number
  entries: { confirmationId: string; dishId: string; calories: number }[]
}

export type Dish = {
  id: string
  name: string
  nameUr: string
  description: string
  descriptionUr: string
  category: string
  calories: number
  allergens: string[]
  ingredients: string[]
  traceFlags: Array<{ allergenId: string; flag: string }>
  thumbnail: string
  modelUrl: string
}

export type Profile = {
  id: string
  name: string
  email: string
  profileComplete: boolean
  language: string
  allergens: string[]
  dietType: string
  calorieGoal: number
}

export type ProfileInput = Pick<Profile, 'language' | 'allergens' | 'dietType' | 'calorieGoal'>

async function getJson<T>(url: string): Promise<T> {
  const response = await fetch(url)
  if (!response.ok) throw new Error(`Request failed: ${response.status}`)
  return response.json() as Promise<T>
}

export const api = live ? liveApi : {
  profile: () => getJson<Profile>('/api/v1/profile/me'),
  completeProfile: (profile: ProfileInput) => fetch('/api/v1/profile/complete', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(profile) }).then((response) => {
    if (!response.ok) throw new Error(`Request failed: ${response.status}`)
    return response.json() as Promise<Profile>
  }),
  menu: () => getJson<{ dishes: Dish[]; total: number }>('/api/v1/menu'),
  today: () => getJson<DailyIntake>('/intake/today'),
  undo: async (idempotencyKey: string) => {
    const result = await fetch('/intake/undo', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ idempotencyKey }),
    })
    if (!result.ok) throw new Error('Undo failed')
    return result.json() as Promise<DailyIntake>
  },
  evaluateIntake: (dishId: string) => fetch('/intake/evaluate', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ dishId }) }).then(async (response) => {
    if (!response.ok) throw new Error(`Request failed: ${response.status}`)
    return response.json() as Promise<{ status: string; remainingAfter: number; remainingBefore: number }>
  }),
  confirmIntake: (dishId: string, idempotencyKey: string) => fetch('/intake/confirm', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ dishId, idempotencyKey }) }).then(async (response) => {
    if (!response.ok) throw new Error(`Request failed: ${response.status}`)
    return response.json() as Promise<DailyIntake & { applied: boolean }>
  }),
}
