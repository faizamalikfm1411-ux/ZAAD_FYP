import { afterEach, describe, expect, it, vi } from 'vitest'
import { markerWaitMs, watchMarker } from './markerWatch'

describe('watchMarker (Mode 2 MindAR lifecycle)', () => {
  afterEach(() => {
    vi.useRealTimers()
  })

  it('starts search on arReady and times out to Mode 1 fallback if marker is never found', () => {
    vi.useFakeTimers()
    const scene = new EventTarget()
    const anchor = new EventTarget()
    const events: string[] = []

    const dispose = watchMarker(scene, anchor, (e) => events.push(e))
    scene.dispatchEvent(new Event('arReady'))
    expect(events).toEqual(['arCameraStarted'])

    vi.advanceTimersByTime(markerWaitMs)
    expect(events).toEqual(['arCameraStarted', 'arMarkerTimeout'])
    dispose()
  })

  it('cancels timeout when targetFound fires and restarts search on targetLost', () => {
    vi.useFakeTimers()
    const scene = new EventTarget()
    const anchor = new EventTarget()
    const events: string[] = []

    const dispose = watchMarker(scene, anchor, (e) => events.push(e))
    scene.dispatchEvent(new Event('arReady'))
    anchor.dispatchEvent(new Event('targetFound'))
    vi.advanceTimersByTime(markerWaitMs * 2)
    expect(events).toEqual(['arCameraStarted', 'arTracking'])

    anchor.dispatchEvent(new Event('targetLost'))
    expect(events).toEqual(['arCameraStarted', 'arTracking', 'arCameraStarted'])
    vi.advanceTimersByTime(markerWaitMs)
    expect(events).toEqual(['arCameraStarted', 'arTracking', 'arCameraStarted', 'arMarkerTimeout'])
    dispose()
  })

  it('reports arStartFailed when MindAR emits arError', () => {
    vi.useFakeTimers()
    const scene = new EventTarget()
    const anchor = new EventTarget()
    const events: string[] = []

    watchMarker(scene, anchor, (e) => events.push(e))
    scene.dispatchEvent(new Event('arError'))
    expect(events).toEqual(['arStartFailed'])
  })
})
