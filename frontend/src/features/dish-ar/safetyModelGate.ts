export type SafetyResult = 'SAFE' | 'CAUTION' | 'DANGER'

export function canShow3D(result: SafetyResult): boolean {
  return result === 'SAFE' || result === 'CAUTION'
}

export function shouldRequestModel(result: SafetyResult): boolean {
  return canShow3D(result)
}
