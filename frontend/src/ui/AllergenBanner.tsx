import { useTranslation } from 'react-i18next'
import Icon from './Icon'
import { icons } from './icons'

export type BannerResult = 'SAFE' | 'CAUTION' | 'DANGER' | 'UNAVAILABLE'

const look = {
  SAFE: { tone: 'success', icon: icons.shieldCheck },
  CAUTION: { tone: 'warning', icon: icons.alert },
  DANGER: { tone: 'error', icon: icons.danger },
  UNAVAILABLE: { tone: 'neutral', icon: icons.info },
} as const

type Props = { result: BannerResult; message: string; className?: string }

/**
 * Figma "Allergen Banner". Each state has its own colour, icon shape and word,
 * so it never relies on colour alone (NFR-UI-02).
 */
export default function AllergenBanner({ result, message, className = '' }: Props) {
  const { t } = useTranslation()
  const { tone, icon } = look[result]
  return (
    <div className={`banner banner-${tone} ${className}`} role={result === 'DANGER' ? 'alert' : 'status'}>
      <Icon src={icon} size={24} className="banner-icon" />
      <div className="banner-text">
        <p className="banner-title t-label">{t(`safety.${result}`)}</p>
        <p className="banner-message t-body-sm">{message}</p>
        <p className="banner-advisory t-caption">{t('safety.advisory')}</p>
      </div>
    </div>
  )
}
