import { describe, expect, it } from 'vitest'
import { readBudget } from '../features/dish-ar/useDishBudget'
import { readGuardian } from '../safety/useMenuGuardian'
import type { AllergyCheckResponse, IntakeEvaluateResponse } from './api'

const id = 'test-slice-rice-bowl'

describe('live Guardian verdicts', () => {
  it.each(['SAFE', 'CAUTION', 'DANGER', 'UNAVAILABLE'] as const)('keeps the server verdict %s', (status) => {
    expect(readGuardian(id, { dishId: id, status }).result).toBe(status)
  })

  it('keeps actions locked when the profile is missing or the response cannot be used', () => {
    const responses = [
      null,
      { dishId: id, status: 'UNAVAILABLE', reasons: ['no_profile'] },
      { dishId: 'previous-dish', status: 'SAFE' },
      { dishId: id, status: 'unexpected' },
    ]
    for (const response of responses) {
      expect(readGuardian(id, response as AllergyCheckResponse | null).result).toBe('UNAVAILABLE')
    }
  })
})

describe('live calorie evaluation', () => {
  const over: IntakeEvaluateResponse = {
    dishId: id, status: 'OVER_BUDGET', consumedTotal: 1600, remaining: 200, remainingAfter: -250, flags: [],
  }
  it('uses the server portion, daily goal and remaining calories', () => {
    expect(readBudget(id, over)).toEqual({
      consumed: 1600, after: 2050, left: -250, added: 450, goal: 1800, fits: false,
    })
  })

  it('blocks confirmation for missing nutrition, missing totals or a different dish', () => {
    expect(readBudget(id, { ...over, status: 'UNAVAILABLE', remainingAfter: null })).toBeNull()
    expect(readBudget(id, { ...over, consumedTotal: NaN })).toBeNull()
    expect(readBudget('different-dish', over)).toBeNull()
  })
})
