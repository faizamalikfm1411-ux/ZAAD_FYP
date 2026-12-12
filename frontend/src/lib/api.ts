import { live, liveApi } from './live'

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
  evaluateIntake: (dishId: string) => fetch('/intake/evaluate', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ dishId }) }).then(async (response) => {
    if (!response.ok) throw new Error(`Request failed: ${response.status}`)
    return response.json() as Promise<{ status: string; remainingAfter: number; remainingBefore: number }>
  }),
  confirmIntake: (dishId: string, idempotencyKey: string) => fetch('/intake/confirm', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ dishId, idempotencyKey }) }).then(async (response) => {
    if (!response.ok) throw new Error(`Request failed: ${response.status}`)
    return response.json() as Promise<{ applied: boolean; remaining: number; consumedTotal: number }>
  }),
}
