// Dual runner (S2-FM-10): the same shared cases the Python Guardian passes must pass here too.
// Python side: shared/rules/test_rules.py and backend/tests/test_guardian_engine.py.
import { describe, expect, it } from 'vitest'
import cases from '../../../../shared/rules/test-cases/cases.json'
import sharedRules from '../../../../shared/rules/safety-rules.json'
import localRules from '../../data/rules.json'
import { evaluateDish } from './index'

type Case = {
  id: string
  description: string
  input: { dish: unknown; profile: unknown }
  expect: { status: string; matches: [string, string][]; traces: [string, string][]; reasons: string[] }
}

const pairs = (items: [string, string][]) => items.map(([a, b]) => `${a}|${b}`).sort()

describe('frontend rules copy', () => {
  it('is identical to shared/rules/safety-rules.json (one rule set, NFR-ARCH-02)', () => {
    expect(localRules).toEqual(sharedRules)
  })
})

describe('TypeScript Guardian matches the shared cases', () => {
  const file = cases as unknown as { count: number; cases: Case[] }
  const list = file.cases
  it('has at least 60 cases with unique ids', () => {
    expect(list.length).toBe(file.count)
    expect(list.length).toBeGreaterThanOrEqual(60)
    expect(new Set(list.map((c) => c.id)).size).toBe(list.length)
  })
  for (const c of list) {
    it(`${c.id}: ${c.description}`, () => {
      const r = evaluateDish(c.input.dish, c.input.profile)
      expect(r.status).toBe(c.expect.status)
      expect(pairs(r.matches.map((m) => [m.allergenId, m.term]))).toEqual(pairs(c.expect.matches))
      expect(pairs(r.traces.map((t) => [t.allergenId, t.flag]))).toEqual(pairs(c.expect.traces))
      expect(r.reasons).toEqual(c.expect.reasons)
    })
  }
})

describe('never SAFE on bad data', () => {
  it('missing dish and profile', () => {
    expect(evaluateDish(undefined, undefined).status).toBe('UNAVAILABLE')
  })
})
