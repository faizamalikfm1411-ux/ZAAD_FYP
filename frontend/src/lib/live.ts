import type { DailyIntake, Dish, Profile, ProfileInput } from './api'
import type { SafetyResult } from '../safety/dishSafety'

export const live = import.meta.env.VITE_ENABLE_MOCKS === 'false'
const base = (import.meta.env.VITE_API_URL || '').replace(/\/$/, '')
let token = ''
let account = ''
let complete = false

async function request<T>(path: string, body?: unknown, method = body ? 'POST' : 'GET'): Promise<T> {
  const response = await fetch(base + path, {
    method, cache: 'no-store',
    headers: {
      ...(body ? { 'Content-Type': 'application/json' } : {}),
      ...(token ? { Authorization: 'Bearer ' + token } : {}),
    },
    body: JSON.stringify(body),
  })
  if (!response.ok) throw new Error(path + ' ' + response.status)
  return response.json()
}

export async function authenticate(email: string, password: string, register: boolean) {
  const auth = await request<{token: string; profileComplete: boolean}>(
    register ? '/auth/register' : '/auth/login', { email, password })
  if (!auth.token) throw new Error('Missing token')
  token = auth.token
  account = email
  complete = auth.profileComplete
}

type Saved = Omit<ProfileInput, 'allergens'> & { allergenIds: string[]; profileComplete: boolean }
function profile(p: Saved): Profile {
  return { ...p, allergens: p.allergenIds, id: account, email: account, name: account }
}

type TextPair = { en: string; ur: string }
type MenuItem = {
  id: string; name: TextPair; description: TextPair; category: string
  nutrition: { caloriesKcal: number }; ingredients: string[]; allergenIds: string[]
  posterUrl: string; glbUrl: string
}

export const liveApi = {
  profile: async () => profile(complete ? await request<Saved>('/profile') : {
    profileComplete: false, language: 'en', allergenIds: [], calorieGoal: 0, dietType: '',
  }),
  completeProfile: async ({ allergens, ...rest }: ProfileInput) => {
    const saved = await request<Saved>('/profile', { ...rest, allergenIds: allergens }, 'PUT')
    complete = saved.profileComplete
    return profile(saved)
  },
  menu: async () => {
    const menu = await request<{dishes: MenuItem[]}>('/menu')
    const dishes: Dish[] = menu.dishes.map(d => ({
      id: d.id, name: d.name.en, nameUr: d.name.ur, category: d.category,
      description: d.description.en, descriptionUr: d.description.ur,
      calories: d.nutrition.caloriesKcal, allergens: d.allergenIds,
      ingredients: d.ingredients, traceFlags: [], thumbnail: d.posterUrl, modelUrl: d.glbUrl,
    }))
    return { dishes, total: dishes.length }
  },
  today: () => request<DailyIntake>('/intake/today'),
  undo: (idempotencyKey: string) => request<DailyIntake>('/intake/undo', {idempotencyKey}),
  evaluateIntake: (dishId: string) => request<{status: string; remainingAfter: number}>('/intake/evaluate', {dishId}),
  confirmIntake: (dishId: string, idempotencyKey: string) =>
    request<DailyIntake & {applied: boolean}>('/intake/confirm', {dishId, idempotencyKey}),
}

export async function guardian(dishId: string): Promise<SafetyResult> {
  const result = await request<{dishId: string; status: string}>('/allergy/check', {dishId})
  const s = result.status
  return result.dishId === dishId && (s === 'SAFE' || s === 'CAUTION' || s === 'DANGER')
    ? s : 'DATA_UNAVAILABLE'
}

export const askAria = (message: string, language: string) =>
  request<{reply: string}>('/aria/message', {message, language, inputMode: 'text'})
