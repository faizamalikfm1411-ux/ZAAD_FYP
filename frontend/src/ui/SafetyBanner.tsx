import { useTranslation } from 'react-i18next'
import type { SafetyResult } from '../safety/dishSafety'

type Props = {
  result: SafetyResult
  dishName: string
  alternative?: string
  acknowledged?: boolean
  onAcknowledge?: () => void
}

export default function SafetyBanner({ result, dishName, alternative, acknowledged = false, onAcknowledge }: Props) {
  const { t } = useTranslation()
  const isCaution = result === 'CAUTION'
  const isDanger = result === 'DANGER'
  const isUnavailable = result === 'DATA_UNAVAILABLE'

  return (
    <div className={`safety-banner safety-banner-${result.toLowerCase()}`} role={isDanger || isUnavailable ? 'alert' : 'status'} aria-live={isDanger || isUnavailable ? 'assertive' : 'polite'} data-safety-result={result}>
      <div className="safety-banner-heading">
        <span className="safety-banner-icon" aria-hidden="true">{isDanger || isCaution || isUnavailable ? '!' : '✓'}</span>
        <strong>{t(`safety.${result}`)}</strong>
      </div>
      <p>{t(`safetyMessage.${result}`, { name: dishName })}</p>
      <p>{t('safetyDisclaimer')}</p>
      {isDanger && alternative && <p>{t('safeAlternative', { name: alternative })}</p>}
      {isCaution && !acknowledged && onAcknowledge && (
        <button type="button" onClick={onAcknowledge}>{t('acknowledgeCaution')}</button>
      )}
      {isCaution && acknowledged && <p className="acknowledged">{t('cautionAcknowledged')}</p>}
    </div>
  )
}
