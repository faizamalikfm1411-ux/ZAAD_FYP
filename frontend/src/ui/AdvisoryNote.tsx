import { useTranslation } from 'react-i18next'
import Icon from './Icon'
import { icons } from './icons'

/** Advisory allergen disclaimer shown with menu and dish results, not only in Settings (FR-ALG-09). */
export default function AdvisoryNote({ className = '' }: { className?: string }) {
  const { t } = useTranslation()
  return (
    <p className={`advisory-note t-caption ${className}`}>
      <Icon src={icons.info} size={14} />
      {t('safety.menuAdvisory')}
    </p>
  )
}
