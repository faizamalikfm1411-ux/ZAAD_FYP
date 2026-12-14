import { Link } from 'react-router'
import { useTranslation } from 'react-i18next'
import Icon from './Icon'
import { icons } from './icons'

/** Figma "ARIA Button": floating dark pill above the bottom nav. */
export default function AriaButton() {
  const { t } = useTranslation()
  return (
    <Link to="/aria" className="aria-fab">
      <span className="aria-fab-avatar"><Icon src={icons.sparkle} size={20} /></span>
      <span className="t-label">{t('aria.ask')}</span>
    </Link>
  )
}
