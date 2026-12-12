import { http, HttpResponse, delay } from 'msw'
import type { Profile } from '../lib/api'
import { mockDishes, mockUser } from './data'

let currentUser: Profile = { ...mockUser }

const json = (body: unknown, init?: ResponseInit) => HttpResponse.json(body as Record<string, unknown>, init)

/** Very small keyword-based stand-in for the ARIA backend (/aria/message). */
function ariaReply(message: string, language: string) {
  const text = message.toLowerCase()
  const urdu = language.startsWith('ur')
  const safe = mockDishes.filter((dish) => !dish.allergens.some((a) => currentUser.allergens.includes(a)) && !dish.ingredients.some((i) => i.includes('nuts')))
  let picks = safe
  if (/protein|muscle|پروٹین/.test(text)) picks = [...safe].sort((a, b) => b.protein - a.protein)
  else if (/light|low|calorie|کم/.test(text)) picks = [...safe].sort((a, b) => a.calories - b.calories)
  else if (/spicy|تیکھ/.test(text)) picks = safe.filter((dish) => dish.ingredients.some((i) => /chilli|chili/.test(i)))
  const dishIds = picks.slice(0, 2).map((dish) => dish.id)
  const reply = urdu
    ? 'آپ کی الرجی اور آج کے بقیہ کیلوریز کے مطابق یہ ڈشز محفوظ ہیں:'
    : 'Based on your allergens and what you have left today, these are safe picks:'
  return { reply, dishIds }
}

export const handlers = [
  http.post('/api/v1/auth/login', async ({ request }) => {
    const body = (await request.json()) as { email?: string; password?: string }
    await delay(400)
    if (!body.email || !body.password) return json({ message: 'Enter your email and password.' }, { status: 400 })
    return json({ accessToken: 'mock-token', user: { ...currentUser, email: body.email } })
  }),
  http.post('/api/v1/auth/register', async ({ request }) => {
    const body = (await request.json()) as { name: string; email: string }
    await delay(400)
    currentUser = { ...mockUser, id: 'user-new', name: body.name, email: body.email, allergens: [], profileComplete: false }
    return json({ accessToken: 'mock-token', user: currentUser })
  }),
  http.post('/api/v1/auth/forgot-password', async () => { await delay(400); return json({ sent: true }) }),
  http.post('/api/v1/auth/change-password', async () => { await delay(400); return json({ changed: true }) }),
  http.get('/api/v1/profile/me', () => json(currentUser)),
  http.put('/api/v1/profile/me', async ({ request }) => {
    const patch = (await request.json()) as Partial<Profile>
    currentUser = { ...currentUser, ...patch }
    return json(currentUser)
  }),
  http.get('/api/v1/menu', () => json({ dishes: mockDishes, total: mockDishes.length })),
  http.get('/api/v1/menu/:dishId', ({ params }) => {
    const dish = mockDishes.find((item) => item.id === params.dishId)
    return dish ? json(dish) : json({ message: 'Dish not found' }, { status: 404 })
  }),
  http.post('/api/v1/aria/message', async ({ request }) => {
    const body = (await request.json()) as { message: string; language: string }
    await delay(700)
    return json(ariaReply(body.message, body.language))
  }),
]
