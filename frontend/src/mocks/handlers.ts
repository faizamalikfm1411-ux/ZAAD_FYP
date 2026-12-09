import { http, HttpResponse } from 'msw'
import { mockDishes, mockUser } from './data'

let currentUser = { ...mockUser }

const json = (body: unknown, init?: ResponseInit) => HttpResponse.json(body as Record<string, unknown>, init)

export const handlers = [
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
