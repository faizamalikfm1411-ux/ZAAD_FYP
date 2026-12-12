import { describe, expect, it } from 'vitest'
import { readFileSync } from 'node:fs'
import { mockDishes, mockUser } from '../mocks/data'
import { findAlternative, getDishSafety, liveDishSafety, shouldMountViewer } from './dishSafety'

describe('safety-gated model viewer', () => {
  it('mounts for SAFE dishes', () => {
    expect(shouldMountViewer('SAFE', false)).toBe(true)
  })

  it('waits for CAUTION acknowledgement', () => {
    expect(shouldMountViewer('CAUTION', false)).toBe(false)
    expect(shouldMountViewer('CAUTION', true)).toBe(true)
  })

  it('never mounts for DANGER dishes', () => {
    expect(shouldMountViewer('DANGER', true)).toBe(false)
  })

  it('does not mount when safety data is unavailable', () => {
    expect(shouldMountViewer('DATA_UNAVAILABLE', true)).toBe(false)
  })
})

describe('dish integration', () => {
  const meal = mockDishes[0]
  const profile = { ...mockUser, profileComplete: true, allergens: ['dairy'] }

  it.each([{ ingredients: [] }, { ingredients: ['   '] }])('blocks missing or blank ingredients even after acknowledgement (%j)', ({ ingredients }) => {
    const dish = { ...meal, ingredients }
    expect(getDishSafety(dish, profile)).toBe('DATA_UNAVAILABLE')
    for (const status of ['SAFE', 'CAUTION'] as const) {
      expect(shouldMountViewer(liveDishSafety(dish, status), true)).toBe(false)
    }
    expect(liveDishSafety(dish, 'DANGER')).toBe('DANGER')
    expect(getDishSafety({ ...dish, allergens: ['dairy'] }, profile)).toBe('DANGER')
  })

  it('only suggests another eligible dish within the remaining calories', () => {
    const choices = [
      { ...meal, id: 'blocked', allergens: ['dairy'], calories: 50 },
      { ...meal, id: 'missing', ingredients: [], calories: 60 },
      { ...meal, id: 'trace', traceFlags: [{ allergenId: 'dairy', flag: 'shared_kitchen' }], calories: 70 },
      meal,
    ]
    expect(findAlternative(choices, 'other', profile, meal.calories - 1)).toBeUndefined()
    expect(findAlternative(choices, 'other', profile, meal.calories)).toBe(meal)
    expect(findAlternative(choices, meal.id, profile, 2000)).toBeUndefined()
  })

  it('advertises only bundled binary models with complete GLB headers', () => {
    const models = mockDishes.filter(dish => dish.modelUrl)
    expect(models.map(dish => dish.id).sort()).toEqual(['dish-burger', 'dish-pizza'])
    for (const dish of models) {
      const file = readFileSync('public' + dish.modelUrl)
      expect(file.toString('ascii', 0, 4)).toBe('glTF')
      expect(file.readUInt32LE(4)).toBe(2)
      expect(file.readUInt32LE(8)).toBe(file.length)
    }
  })
})
