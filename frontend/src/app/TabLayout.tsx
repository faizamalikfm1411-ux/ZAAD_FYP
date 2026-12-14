import { Outlet, useLocation } from 'react-router'
import BottomNav from '../ui/BottomNav'
import AriaButton from '../ui/AriaButton'

const TABS = ['/home', '/favourites', '/scan', '/profile', '/settings']

/**
 * Signed-in app shell. Phone/tablet: bottom nav on the five tab screens only (detail screens such as
 * a dish, ARIA or profile edit have their own back bar, as in Figma). Desktop: the nav is a sidebar
 * on every screen here, so the app always reads as a web app (responsive.css).
 */
export default function TabLayout() {
  const { pathname } = useLocation()
  const isTab = TABS.includes(pathname)
  return (
    <div className={`tab-layout ${isTab ? '' : 'is-detail'}`}>
      <main className="tab-screen">
        <Outlet />
      </main>
      {pathname === '/home' && <AriaButton />}
      <BottomNav />
    </div>
  )
}
