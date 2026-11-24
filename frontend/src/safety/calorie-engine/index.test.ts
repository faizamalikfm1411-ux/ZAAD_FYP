// Mirrors backend/tests/test_calorie.py so the browser and the backend agree (S2-KF-12).
import { describe, expect, it } from 'vitest'
import { IntakeError, confirmConsumed, consumedTotal, evaluateDishBudget, newSession, remaining, undoConsumed } from './index'

const D = (id = 'd1', calories = 500, extra: Record<string, unknown> = {}) => ({ id, calories, ...extra })

describe('goal and diet type', () => {
  it('goal is mandatory, no default', () => {
    for (const bad of [null, undefined, 0, -5, '2000', true, NaN, Infinity]) {
      expect(() => newSession(bad, 'maintenance')).toThrow(IntakeError)
    }
  })
  it('unknown diet type is rejected', () => {
    expect(() => newSession(2000, 'halal')).toThrow(IntakeError)
  })
})

describe('evaluate (read-only)', () => {
  it('viewing never changes intake', () => {
    const s = newSession(2000, 'maintenance')
    const before = JSON.stringify(s)
    evaluateDishBudget(s, D())
    expect(JSON.stringify(s)).toBe(before)
    expect(consumedTotal(s)).toBe(0)
  })
  it('fits exactly on budget, over by one does not', () => {
    const s = newSession(1000, 'maintenance')
    expect(evaluateDishBudget(s, D('d', 1000)).status).toBe('FITS')
    const r = evaluateDishBudget(s, D('d', 1001))
    expect(r.status).toBe('OVER_BUDGET')
    expect(r.remainingAfter).toBe(-1)
  })
  it('budget uses confirmed meals only', () => {
    let [s] = confirmConsumed(newSession(1000, 'maintenance'), D('d', 600), 'c1')
    expect(remaining(s)).toBe(400)
    expect(evaluateDishBudget(s, D('d', 401)).status).toBe('OVER_BUDGET')
    expect(evaluateDishBudget(s, D('d', 400)).status).toBe('FITS')
    ;[s] = undoConsumed(s, 'c1')
    expect(remaining(s)).toBe(1000)
  })
  it('missing nutrition is never FITS', () => {
    for (const bad of [null, undefined, {}, { calories: null }, { calories: '500' }, { calories: -1 }, { calories: NaN }]) {
      const r = evaluateDishBudget(newSession(2000, 'maintenance'), bad)
      expect(r.status).toBe('UNAVAILABLE')
      expect(r.reason).toBe('missing_nutrition')
    }
  })
})

describe('confirm and undo', () => {
  it('confirm is idempotent', () => {
    const s = newSession(2000, 'maintenance')
    const [s1, a1] = confirmConsumed(s, D('d', 500), 'c1')
    const [s2, a2] = confirmConsumed(s1, D('d', 500), 'c1')
    expect([a1, a2]).toEqual([true, false])
    expect(consumedTotal(s2)).toBe(500)
    expect(s2.consumed).toHaveLength(1)
  })
  it('two different confirmations both count', () => {
    let s = newSession(2000, 'maintenance')
    ;[s] = confirmConsumed(s, D('d', 500), 'c1')
    ;[s] = confirmConsumed(s, D('d', 500), 'c2')
    expect(consumedTotal(s)).toBe(1000)
  })
  it('confirm does not mutate its input', () => {
    const s = newSession(2000, 'maintenance')
    confirmConsumed(s, D(), 'c1')
    expect(s.consumed).toEqual([])
  })
  it('undo and repeated undo', () => {
    let s = newSession(2000, 'maintenance')
    ;[s] = confirmConsumed(s, D('d', 500), 'c1')
    const [s1, a] = undoConsumed(s, 'c1')
    const [s2, b] = undoConsumed(s1, 'c1')
    expect([a, b]).toEqual([true, false])
    expect(consumedTotal(s2)).toBe(0)
  })
  it('undo of unknown id is a no-op', () => {
    const s = newSession(2000, 'maintenance')
    expect(undoConsumed(s, 'nope')).toEqual([s, false])
  })
  it('confirming over budget is allowed and remaining goes negative', () => {
    const [s, ok] = confirmConsumed(newSession(500, 'weight_loss'), D('d', 800), 'c1')
    expect(ok).toBe(true)
    expect(remaining(s)).toBe(-300)
  })
  it('bad confirmation ids and dishes are rejected', () => {
    const s = newSession(2000, 'maintenance')
    for (const cid of [null, '', '  ', 5]) expect(() => confirmConsumed(s, D(), cid)).toThrow(IntakeError)
    for (const dish of [null, {}, { id: 'x' }, { calories: 100 }, { id: 'x', calories: -1 }]) {
      expect(() => confirmConsumed(s, dish, 'c1')).toThrow(IntakeError)
    }
  })
})

describe('diet flags', () => {
  it('weight_loss', () => {
    const r = evaluateDishBudget(newSession(3000, 'weight_loss'), D('d', 720, { fat: 38 }))
    expect(r.flags).toEqual(['high_calorie', 'high_fat'])
  })
  it('muscle_gain', () => {
    expect(evaluateDishBudget(newSession(3000, 'muscle_gain'), D('d', 300, { protein: 10 })).flags).toEqual(['low_protein'])
  })
  it('diabetic_friendly', () => {
    expect(evaluateDishBudget(newSession(3000, 'diabetic_friendly'), D('d', 400, { sugar: 45, carbs: 80 })).flags).toEqual(['high_sugar', 'high_carb'])
  })
  it('heart_healthy', () => {
    const r = evaluateDishBudget(newSession(3000, 'heart_healthy'), D('d', 400, { saturatedFat: 12, ingredients: ['Basmati', 'GHEE'] }))
    expect(r.flags).toEqual(['high_saturated_fat', 'heavy_ghee'])
  })
  it('maintenance has no flags', () => {
    expect(evaluateDishBudget(newSession(3000, 'maintenance'), D('d', 900, { fat: 60 })).flags).toEqual([])
  })
})
