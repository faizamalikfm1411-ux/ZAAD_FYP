import { Outlet } from 'react-router'
import { useTranslation } from 'react-i18next'
import Icon from '../ui/Icon'
import { icons } from '../ui/icons'
import { asset } from '../lib/asset'

/**
 * Wraps the signed-out and setup screens (language, sign in/up, forgot password, onboarding, greeting).
 * Phone: the brand panel is hidden and each screen shows exactly as in Figma.
 * Desktop: a split web layout — brand panel with food photo on one side, the screen's form on the other.
 */
export default function WelcomeLayout() {
  const { t } = useTranslation()
  const points = [
    { icon: icons.shield, title: t('web.point1Title'), body: t('web.point1Body') },
    { icon: icons.cube, title: t('web.point2Title'), body: t('web.point2Body') },
    { icon: icons.sparkle, title: t('web.point3Title'), body: t('web.point3Body') },
  ]
  return (
    <div className="welcome-layout">
      <aside className="welcome-aside" aria-hidden="true">
        <img className="welcome-photo" src={asset('/dishes/zaad-hero.jpg')} alt="" decoding="async" />
        <div className="welcome-shade" />
        <div className="welcome-content">
          <div className="welcome-brand">
            <span className="brand-tile"><Icon src={icons.leafLg} size={20} /></span>
            <span className="t-h3">ZAAD</span>
          </div>
          <div className="welcome-copy">
            <h2 className="welcome-headline">{t('web.headline')}</h2>
            <p className="t-body-lg">{t('web.tagline')}</p>
          </div>
          <ul className="welcome-points">
            {points.map((p) => (
              <li key={p.title}>
                <span className="welcome-point-icon"><Icon src={p.icon} size={20} /></span>
                <span>
                  <span className="t-h4">{p.title}</span>
                  <span className="t-body-sm">{p.body}</span>
                </span>
              </li>
            ))}
          </ul>
        </div>
      </aside>
      <div className="welcome-main">
        <Outlet />
      </div>
    </div>
  )
}
