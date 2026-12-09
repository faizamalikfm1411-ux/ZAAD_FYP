import { describe, expect, it } from 'vitest'
import { shouldMountViewer } from './dishSafety'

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
