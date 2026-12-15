export const markerWaitMs = 12000

export type MarkerEvent = 'arCameraStarted' | 'arTracking' | 'arMarkerTimeout' | 'arStartFailed'

/**
 * Watches MindAR lifecycle events and triggers a fallback prompt if the
 * printed table marker isn't detected within `markerWaitMs` (SRS FR-AR-04).
 */
export function watchMarker(
  scene: EventTarget,
  anchor: EventTarget,
  update: (event: MarkerEvent) => void,
  waitMs = markerWaitMs,
) {
  let timer: ReturnType<typeof setTimeout> | undefined
  let tracking = false

  function search() {
    if (timer !== undefined) return
    tracking = false
    timer = setTimeout(() => {
      dispose()
      update('arMarkerTimeout')
    }, waitMs)
    update('arCameraStarted')
  }

  function ready() {
    if (!tracking) search()
  }

  function found() {
    tracking = true
    if (timer !== undefined) {
      clearTimeout(timer)
      timer = undefined
    }
    update('arTracking')
  }

  function failed() {
    dispose()
    update('arStartFailed')
  }

  function dispose() {
    if (timer !== undefined) {
      clearTimeout(timer)
      timer = undefined
    }
    scene.removeEventListener('arReady', ready)
    scene.removeEventListener('arError', failed)
    anchor.removeEventListener('targetFound', found)
    anchor.removeEventListener('targetLost', search)
  }

  scene.addEventListener('arReady', ready)
  scene.addEventListener('arError', failed)
  anchor.addEventListener('targetFound', found)
  anchor.addEventListener('targetLost', search)
  return dispose
}
