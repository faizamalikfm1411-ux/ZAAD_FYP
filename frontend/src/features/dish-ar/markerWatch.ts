export const markerWaitMs = 10000

// Start the search clock only after camera permission and tracker initialization.
export function watchMarker(scene: EventTarget, anchor: EventTarget,
  update: (event: 'arCameraStarted' | 'arTracking' | 'arMarkerTimeout' | 'arStartFailed') => void) {
  let timer: ReturnType<typeof setTimeout> | undefined
  let tracking = false

  function search() {
    if (timer !== undefined) return
    tracking = false
    timer = setTimeout(() => {
      dispose()
      update('arMarkerTimeout')
    }, markerWaitMs)
    update('arCameraStarted')
  }
  function ready() {
    if (!tracking) search()
  }
  function found() {
    tracking = true
    clearTimeout(timer)
    timer = undefined
    update('arTracking')
  }
  function failed() {
    dispose()
    update('arStartFailed')
  }
  function dispose() {
    clearTimeout(timer)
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
