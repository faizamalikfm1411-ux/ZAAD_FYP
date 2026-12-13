import { http, HttpResponse, delay } from 'msw'
import type { Profile } from '../lib/api'
import { mockDishes, mockUser } from './data'

let currentUser: Profile = { ...mockUser }

const json = (body: unknown, init?: ResponseInit) => HttpResponse.json(body as Record<string, unknown>, init)

/** Very small keyword-based stand-in for the ARIA backend (/aria/message). */
function ariaReply(message: string, language: string) {
  const text = message.toLowerCase()
  const urdu = language.startsWith('ur')
  // Only dishes with ingredient data, none of the user's allergens and no trace / shared-kitchen warning.
  const safe = mockDishes.filter((dish) =>
    dish.ingredients.length > 0 &&
    !dish.allergens.some((a) => currentUser.allergens.includes(a)) &&
    !dish.ingredients.some((i) => /nuts|may contain|traces|shared/i.test(i)))
  let picks = safe
  if (/protein|muscle|پروٹین/.test(text)) picks = [...safe].sort((a, b) => b.protein - a.protein)
  else if (/light|low|calorie|کم/.test(text)) picks = [...safe].sort((a, b) => a.calories - b.calories)
  else if (/spicy|تیکھ/.test(text)) picks = safe.filter((dish) => dish.ingredients.some((i) => /chilli|chili/.test(i)))
  const dishIds = picks.slice(0, 2).map((dish) => dish.id)
  const reply = urdu
    ? 'ان ڈشز میں آپ کی الرجی کی چیزیں درج نہیں اور یہ آج کے بقیہ ہدف میں آتی ہیں:'
    : "These dishes don't list your allergens and fit what you have left today:"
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
    currentUser = { ...mockUser, id: 'user-new', name: body.name, email: body.email, allergens: [], profileComplete: false, tasteHistory: [] }
    return json({ accessToken: 'mock-token', user: currentUser })
  }),
  http.post('/api/v1/auth/google', async () => {
    await delay(300)
    currentUser = { ...mockUser, id: 'user-google-01', name: 'Google Diner', email: 'google.diner@example.com', allergens: [], profileComplete: true }
    return json({ accessToken: 'mock-google-token', user: currentUser })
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
    // Demo switch for the ARIA fallback state: localStorage.setItem('zaad.mockAriaDown', '1')
    if (localStorage.getItem('zaad.mockAriaDown') === '1') return json({ message: 'ARIA service unavailable' }, { status: 503 })
    return json(ariaReply(body.message, body.language))
  }),
]
