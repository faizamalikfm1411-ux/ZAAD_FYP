import { setupServer } from 'msw/node'
import { expect, it } from 'vitest'
import { handlers } from './handlers'

it('previews without recording, deduplicates retries and reverses a serving', async () => {
  const server = setupServer(...handlers)
  server.listen({ onUnhandledRequest: 'error' })
  async function call(path: string, body?: object) {
    const response = await fetch('http://localhost/intake/' + path, body ? {
      method: 'POST', body: JSON.stringify(body),
    } : {})
    expect(response.ok).toBe(true)
    return response.json()
  }
  try {
    const meal = {dishId: 'dish-pizza', idempotencyKey: 'demo-1'}
    const start = await call('today')
    expect((await call('evaluate', meal)).remainingAfter).toBe(start.remaining - 720)
    expect(await call('today')).toEqual(start)
    expect((await call('confirm', meal)).applied).toBe(true)
    expect((await call('confirm', meal)).applied).toBe(false)
    expect((await call('today')).consumedTotal).toBe(720)
    expect((await call('undo', meal)).remaining).toBe(start.remaining)
    expect(await call('today')).toEqual(start)
  } finally {
    server.close()
  }
})
