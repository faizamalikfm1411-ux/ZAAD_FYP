import { afterEach, expect, it, vi } from 'vitest'
import { markerWaitMs, watchMarker } from './markerWatch'

function setup() {
  vi.useFakeTimers()
  const scene = new EventTarget()
  const anchor = new EventTarget()
  const events: string[] = []
  const stop = watchMarker(scene, anchor, event => events.push(event))
  return { scene, anchor, events, stop }
}

afterEach(() => { vi.useRealTimers() })

it('waits for readiness, then falls back once and ignores late detections', () => {
  const {scene, anchor, events} = setup()
  vi.advanceTimersByTime(30000)
  expect(events).toEqual([])
  scene.dispatchEvent(new Event('arReady'))
  vi.advanceTimersByTime(markerWaitMs)
  anchor.dispatchEvent(new Event('targetFound'))
  expect(events).toEqual(['arCameraStarted', 'arMarkerTimeout'])
})

it('keeps tracking, allows reacquisition, and times out a sustained loss', () => {
  const {scene, anchor, events} = setup()
  scene.dispatchEvent(new Event('arReady'))
  anchor.dispatchEvent(new Event('targetFound'))
  vi.advanceTimersByTime(20000)
  anchor.dispatchEvent(new Event('targetLost'))
  vi.advanceTimersByTime(9000)
  anchor.dispatchEvent(new Event('targetFound'))
  vi.advanceTimersByTime(20000)
  expect(events.at(-1)).toBe('arTracking')
  anchor.dispatchEvent(new Event('targetLost'))
  vi.advanceTimersByTime(markerWaitMs)
  expect(events.at(-1)).toBe('arMarkerTimeout')
})

it('cancels the search on camera error or manual exit', () => {
  for (const fail of [true, false]) {
    const {scene, events, stop} = setup()
    scene.dispatchEvent(new Event('arReady'))
    if (fail) scene.dispatchEvent(new Event('arError'))
    else stop()
    vi.runAllTimers()
    expect(events.at(-1)).toBe(fail ? 'arStartFailed' : 'arCameraStarted')
  }
})
