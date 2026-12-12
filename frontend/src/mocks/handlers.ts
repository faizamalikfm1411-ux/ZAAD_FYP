import { http, HttpResponse } from 'msw'
import { mockDishes, mockUser } from './data'

let currentUser = { ...mockUser }

const json = (body: unknown, init?: ResponseInit) => HttpResponse.json(body as Record<string, unknown>, init)

const origin = globalThis.location?.origin ?? 'http://localhost'
const meals = new Map<string, { confirmationId: string; dishId: string; calories: number }>()
let day = ''
function today() {
  const date = new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Karachi' })
  if (date !== day) {
    meals.clear()
    day = date
  }
  const entries = [...meals.values()]
  const consumedTotal = entries.reduce((sum, entry) => sum + entry.calories, 0)
  const dailyGoal = currentUser.calorieGoal
  return { entries, consumedTotal, dailyGoal, remaining: dailyGoal - consumedTotal }
}

export const handlers = [
  http.get(origin + '/intake/today', () => json(today())),
  http.post(origin + '/intake/:action', async ({request, params}) => {
    const {dishId, idempotencyKey: key} = await request.json() as {dishId?: string; idempotencyKey?: string}
    const {remaining} = today()
    if (params.action === 'undo' && key) {
      const applied = meals.delete(key)
      return json({...today(), applied})
    }
    const dish = mockDishes.find(item => item.id === dishId)
    if (!dish) return json({}, { status: 404 })
    if (params.action === 'evaluate') {
      const remainingAfter = remaining - dish.calories
      return json({remainingAfter, remainingBefore: remaining, status: remainingAfter < 0 ? 'OVER_BUDGET' : 'FITS'})
    }
    if (params.action !== 'confirm' || !key) return json({}, { status: 422 })
    const applied = !meals.has(key)
    if (applied) meals.set(key, { confirmationId: key, dishId: dish.id, calories: dish.calories })
    return json({...today(), applied})
  }),
  http.post('/api/v1/auth/login', async ({ request }) => {
    const body = (await request.json()) as { email?: string }
    return json({ accessToken: 'mock-token', user: { ...mockUser, email: body.email ?? mockUser.email } })
  }),
  http.get('/api/v1/profile/me', () => json(currentUser)),
  http.post('/api/v1/profile/complete', async ({ request }) => {
    const profile = await request.json() as { language?: string; allergens?: string[]; dietType?: string; calorieGoal?: number }
    if (!Number.isFinite(profile.calorieGoal) || (profile.calorieGoal ?? 0) <= 0 || !profile.dietType || !['en', 'ur'].includes(profile.language ?? '')) {
      return json({ message: 'Invalid profile' }, { status: 422 })
    }
    currentUser = { ...currentUser, ...profile, profileComplete: true }
    return json(currentUser)
  }),
  http.get('/api/v1/menu', () => json({ dishes: mockDishes, total: mockDishes.length })),
  http.get('/api/v1/menu/:dishId', ({ params }) => {
    const dish = mockDishes.find((item) => item.id === params.dishId)
    return dish ? json(dish) : json({ message: 'Dish not found' }, { status: 404 })
  }),
]
