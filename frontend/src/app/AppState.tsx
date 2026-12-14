import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { api, apiBaseUrl, isLiveApi, setAuthToken, setUnauthorizedHandler, type Dish, type Profile } from '../lib/api'

export type Theme = 'light' | 'dark' | 'system'
export type IntakeEntry = { id: string; dishId: string; calories: number; at: number }

type Persisted = {
  token: string | null
  user: Profile | null
  favourites: string[]
  intake: { day: string; entries: IntakeEntry[] }
  theme: Theme
  prefs: Prefs
}

export type Prefs = { voiceGuidance: boolean; voiceCommands: boolean; proactive: boolean }

// Isolate persisted sessions by mock vs live backend origin so mock tokens never leak to real APIs.
const STORAGE_KEY = isLiveApi ? `zaad-state-v1:live:${apiBaseUrl || 'same-origin'}` : 'zaad-state-v1:mock'
const today = () => new Date().toISOString().slice(0, 10)
const initial: Persisted = { token: null, user: null, favourites: [], intake: { day: today(), entries: [] }, theme: 'system', prefs: { voiceGuidance: true, voiceCommands: true, proactive: true } }

function isValidLiveJwt(token: string | null): boolean {
  return Boolean(token && !token.startsWith('mock-') && token.split('.').length === 3)
}

function load(): Persisted {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (!raw) return initial
    const saved = { ...initial, ...(JSON.parse(raw) as Partial<Persisted>) }
    if (isLiveApi && saved.token && !isValidLiveJwt(saved.token)) {
      return { ...initial, theme: saved.theme, prefs: saved.prefs }
    }
    // A new day starts a fresh intake log.
    if (saved.intake.day !== today()) saved.intake = { day: today(), entries: [] }
    return saved
  } catch {
    return initial
  }
}

type AppState = Persisted & {
  menu: Dish[]
  menuStatus: 'loading' | 'ready' | 'error'
  consumed: number
  remaining: number
  signIn: (email: string, password: string) => Promise<void>
  signInWithGoogle: (credential: string) => Promise<boolean>
  register: (name: string, email: string, password: string) => Promise<void>
  signOut: () => void
  updateProfile: (patch: Partial<Profile>) => Promise<void>
  toggleFavourite: (dishId: string) => void
  logIntake: (dish: Dish) => IntakeEntry
  undoIntake: (entryId: string) => void
  setTheme: (theme: Theme) => void
  setPref: (key: keyof Prefs, value: boolean) => void
  reloadMenu: () => void
}

const Ctx = createContext<AppState | null>(null)

export function AppStateProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<Persisted>(() => {
    const loaded = load()
    if (loaded.token) setAuthToken(loaded.token, loaded.user ? { email: loaded.user.email, name: loaded.user.name } : undefined)
    return loaded
  })
  const [menu, setMenu] = useState<Dish[]>([])
  const [menuStatus, setMenuStatus] = useState<AppState['menuStatus']>(isLiveApi && !state.token ? 'ready' : 'loading')

  useEffect(() => {
    setAuthToken(state.token, state.user ? { email: state.user.email, name: state.user.name } : undefined)
  }, [state.token, state.user])

  useEffect(() => {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(state)) } catch { /* storage unavailable */ }
  }, [state])

  // Theme: explicit choice wins, otherwise follow the system setting.
  useEffect(() => {
    const media = window.matchMedia('(prefers-color-scheme: dark)')
    const apply = () => {
      const dark = state.theme === 'dark' || (state.theme === 'system' && media.matches)
      document.documentElement.dataset.theme = dark ? 'dark' : 'light'
      document.querySelector('meta[name="theme-color"]')?.setAttribute('content', dark ? '#141414' : '#ffffff')
    }
    apply()
    media.addEventListener('change', apply)
    return () => media.removeEventListener('change', apply)
  }, [state.theme])

  const reloadMenu = useCallback(() => {
    if (isLiveApi && !state.token) {
      setMenu([])
      setMenuStatus('ready')
      return
    }
    setMenuStatus('loading')
    api.menu()
      .then((res) => { setMenu(res.dishes); setMenuStatus('ready') })
      .catch(() => {
        // Retry once after 3s in case Render free-tier backend is waking from cold start.
        if (!isLiveApi) { setMenuStatus('error'); return }
        window.setTimeout(() => {
          api.menu()
            .then((res) => { setMenu(res.dishes); setMenuStatus('ready') })
            .catch(() => setMenuStatus('error'))
        }, 3000)
      })
  }, [state.token])
  useEffect(reloadMenu, [reloadMenu])

  // In live mode, sync today's confirmed intake (and re-push profile if an in-memory dev server restarted).
  useEffect(() => {
    if (!isLiveApi || !state.token) return
    let active = true
    api.intakeToday().then((res) => {
      if (!active || !res?.consumed) return
      const entries: IntakeEntry[] = res.consumed.map((item) => ({
        id: item.confirmationId,
        dishId: item.dishId,
        calories: item.calories,
        at: Date.now(),
      }))
      setState((s) => ({ ...s, intake: { day: res.day ?? today(), entries } }))
    }).catch(() => {
      if (active && state.user?.profileComplete) {
        void api.updateProfile({}, state.user).catch(() => { /* backend may be pre-PR-#66 */ })
      }
    })
    return () => { active = false }
  }, [state.token, state.user])

  const signIn = useCallback(async (email: string, password: string) => {
    const res = await api.login(email, password)
    setAuthToken(res.accessToken, { email: res.user.email, name: res.user.name })
    setState((s) => ({ ...s, token: res.accessToken, user: res.user }))
  }, [])

  const signInWithGoogle = useCallback(async (credential: string) => {
    const res = await api.googleLogin(credential)
    setAuthToken(res.accessToken, { email: res.user.email, name: res.user.name })
    setState((s) => ({ ...s, token: res.accessToken, user: res.user }))
    return res.user.profileComplete
  }, [])

  const register = useCallback(async (name: string, email: string, password: string) => {
    const res = await api.register(name, email, password)
    setAuthToken(res.accessToken, { email: res.user.email, name: res.user.name })
    setState((s) => ({ ...s, token: res.accessToken, user: res.user, favourites: [], intake: { day: today(), entries: [] } }))
  }, [])

  const signOut = useCallback(() => {
    setAuthToken(null)
    setState((s) => ({ ...initial, theme: s.theme, prefs: s.prefs }))
  }, [])

  // Auto-sign out on 401 (expired/invalid JWT) so the user gets a clean login screen instead of stuck errors.
  useEffect(() => {
    setUnauthorizedHandler(signOut)
    return () => setUnauthorizedHandler(null)
  }, [signOut])

  const updateProfile = useCallback(async (patch: Partial<Profile>) => {
    const user = await api.updateProfile(patch, state.user)
    setState((s) => ({ ...s, user }))
  }, [state.user])

  const toggleFavourite = useCallback((dishId: string) => {
    setState((s) => ({
      ...s,
      favourites: s.favourites.includes(dishId) ? s.favourites.filter((id) => id !== dishId) : [...s.favourites, dishId],
    }))
  }, [])

  const logIntake = useCallback((dish: Dish) => {
    const entry: IntakeEntry = { id: crypto.randomUUID(), dishId: dish.id, calories: dish.calories, at: Date.now() }
    setState((s) => ({ ...s, intake: { day: today(), entries: [...s.intake.entries, entry] } }))
    if (isLiveApi) {
      void api.confirmIntake(dish.id, entry.id).catch(() => { /* tolerate pre-PR-#66 staging */ })
    }
    return entry
  }, [])

  const undoIntake = useCallback((entryId: string) => {
    setState((s) => ({ ...s, intake: { ...s.intake, entries: s.intake.entries.filter((e) => e.id !== entryId) } }))
    if (isLiveApi) {
      void api.undoIntake(entryId).catch(() => { /* tolerate pre-PR-#66 staging */ })
    }
  }, [])

  const setTheme = useCallback((theme: Theme) => setState((s) => ({ ...s, theme })), [])
  const setPref = useCallback((key: keyof Prefs, value: boolean) => setState((s) => ({ ...s, prefs: { ...s.prefs, [key]: value } })), [])

  const value = useMemo<AppState>(() => {
    const consumed = state.intake.entries.reduce((sum, e) => sum + e.calories, 0)
    const goal = state.user?.calorieGoal ?? 2000
    return {
      ...state, menu, menuStatus, consumed, remaining: goal - consumed,
      signIn, signInWithGoogle, register, signOut, updateProfile, toggleFavourite, logIntake, undoIntake, setTheme, setPref, reloadMenu,
    }
  }, [state, menu, menuStatus, signIn, signInWithGoogle, register, signOut, updateProfile, toggleFavourite, logIntake, undoIntake, setTheme, setPref, reloadMenu])

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}

export function useApp() {
  const ctx = useContext(Ctx)
  if (!ctx) throw new Error('useApp must be used inside AppStateProvider')
  return ctx
}

/** Signed-in user; screens behind the auth guard can rely on it. */
export function useUser() {
  const { user } = useApp()
  if (!user) throw new Error('useUser needs a signed-in user')
  return user
}
