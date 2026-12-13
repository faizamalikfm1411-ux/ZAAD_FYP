import { BrowserRouter, Navigate, Outlet, Route, Routes, useLocation } from 'react-router'
import { AppStateProvider, useApp } from './AppState'
import TabLayout from './TabLayout'
import WelcomeLayout from './WelcomeLayout'
import LanguageScreen from '../features/onboarding/LanguageScreen'
import AllergensScreen from '../features/onboarding/AllergensScreen'
import GoalScreen from '../features/onboarding/GoalScreen'
import GreetingScreen from '../features/onboarding/GreetingScreen'
import SignInScreen from '../features/auth/SignInScreen'
import SignUpScreen from '../features/auth/SignUpScreen'
import ForgotPasswordScreen from '../features/auth/ForgotPasswordScreen'
import ChangePasswordScreen from '../features/auth/ChangePasswordScreen'
import HomeScreen from '../features/menu/HomeScreen'
import DishDetailScreen from '../features/dish-ar/DishDetailScreen'
import ArViewScreen from '../features/dish-ar/ArViewScreen'
import ScanScreen from '../features/menu/ScanScreen'
import AriaScreen from '../features/aria/AriaScreen'
import PicksScreen from '../features/menu/PicksScreen'
import FavouritesScreen from '../features/menu/FavouritesScreen'
import ProfileScreen from '../features/profile/ProfileScreen'
import ProfileEditScreen from '../features/profile/ProfileEditScreen'
import SettingsScreen from '../features/profile/SettingsScreen'

/** Signed-in users only; unfinished profiles go to onboarding first. */
function RequireAuth({ allowIncomplete = false }: { allowIncomplete?: boolean }) {
  const { user } = useApp()
  const location = useLocation()
  if (!user) return <Navigate to="/signin" replace state={{ from: location.pathname }} />
  if (!allowIncomplete && !user.profileComplete) return <Navigate to="/onboarding/language" replace />
  return <Outlet />
}

/** Signed-out screens bounce signed-in users to the menu. */
function PublicOnly() {
  const { user } = useApp()
  return user ? <Navigate to={user.profileComplete ? '/greeting' : '/onboarding/language'} replace /> : <Outlet />
}

function FirstRun() {
  const { user } = useApp()
  if (user) return <Navigate to={user.profileComplete ? '/home' : '/onboarding/language'} replace />
  return <Navigate to="/welcome" replace />
}

export default function App() {
  return (
    <AppStateProvider>
      <BrowserRouter basename={import.meta.env.BASE_URL.replace(/\/$/, '') || '/'}>
        <div className="app-frame">
          <Routes>
            <Route index element={<FirstRun />} />
            <Route element={<WelcomeLayout />}>
              <Route path="welcome" element={<LanguageScreen />} />
              <Route element={<PublicOnly />}>
                <Route path="signin" element={<SignInScreen />} />
                <Route path="signup" element={<SignUpScreen />} />
                <Route path="forgot-password" element={<ForgotPasswordScreen />} />
              </Route>
              <Route element={<RequireAuth allowIncomplete />}>
                {/* After sign-up: choose language first, then allergens and goal. */}
                <Route path="onboarding/language" element={<LanguageScreen />} />
                <Route path="onboarding/allergens" element={<AllergensScreen />} />
                <Route path="onboarding/goal" element={<GoalScreen />} />
              </Route>
              <Route element={<RequireAuth />}>
                <Route path="greeting" element={<GreetingScreen />} />
              </Route>
            </Route>
            <Route element={<RequireAuth />}>
              {/* Main nav: bottom bar on phone (tabs only), sidebar on desktop (all of these). */}
              <Route element={<TabLayout />}>
                <Route path="home" element={<HomeScreen />} />
                <Route path="favourites" element={<FavouritesScreen />} />
                <Route path="picks" element={<PicksScreen />} />
                <Route path="scan" element={<ScanScreen />} />
                <Route path="profile" element={<ProfileScreen />} />
                <Route path="settings" element={<SettingsScreen />} />
                <Route path="dish/:dishId" element={<DishDetailScreen />} />
                <Route path="aria" element={<AriaScreen />} />
                <Route path="profile/edit" element={<ProfileEditScreen />} />
                <Route path="settings/password" element={<ChangePasswordScreen />} />
              </Route>
              <Route path="dish/:dishId/ar" element={<ArViewScreen />} />
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </div>
      </BrowserRouter>
    </AppStateProvider>
  )
}
