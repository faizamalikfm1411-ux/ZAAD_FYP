import { NavLink } from 'react-router'
import { useTranslation } from 'react-i18next'
import Icon from './Icon'
import { icons } from './icons'

const tabs = [
  { to: '/home', icon: icons.home, key: 'home' },
  { to: '/favourites', icon: icons.heart, key: 'favourites' },
  { to: '/scan', icon: icons.scan, key: 'scan', raised: true },
  { to: '/profile', icon: icons.user, key: 'profile' },
  { to: '/settings', icon: icons.settings, key: 'settings' },
] as const

/**
 * Figma "Bottom Nav": 5 tabs, the Scan tab is a raised yellow button.
 * From 1024px wide the same nav becomes a left sidebar (logo, tabs, ARIA link) — see responsive.css.
 */
export default function BottomNav() {
  const { t } = useTranslation()
  return (
    <nav className="bottom-nav" aria-label={t('nav.label')}>
      <div className="nav-brand">
        <span className="brand-tile"><Icon src={icons.leafLg} size={18} /></span>
        <span className="t-h3">ZAAD</span>
      </div>
      {tabs.map((tab) => (
        <NavLink key={tab.to} to={tab.to} className={({ isActive }) => `nav-tab ${'raised' in tab ? 'nav-tab-scan' : ''} ${isActive ? 'is-active' : ''}`}>
          {'raised' in tab ? (
            <span className="nav-scan-button"><Icon src={tab.icon} size={24} /></span>
          ) : (
            <Icon src={tab.icon} size={24} />
          )}
          <span className="t-label-sm nav-label">{t(`nav.${tab.key}`)}</span>
        </NavLink>
      ))}
      <NavLink to="/aria" className="nav-aria">
        <span className="aria-fab-avatar"><Icon src={icons.sparkle} size={20} /></span>
        <span className="t-label">{t('aria.ask')}</span>
      </NavLink>
    </nav>
  )
}
