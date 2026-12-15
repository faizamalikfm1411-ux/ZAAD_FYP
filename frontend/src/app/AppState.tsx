import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { api, type Dish, type Profile } from '../lib/api'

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

const STORAGE_KEY = 'zaad-state-v1'
const today = () => new Date().toISOString().slice(0, 10)
const initial: Persisted = { token: null, user: null, favourites: [], intake: { day: today(), entries: [] }, theme: 'system', prefs: { voiceGuidance: true, voiceCommands: true, proactive: true } }

function load(): Persisted {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (!raw) return initial
    const saved = { ...initial, ...(JSON.parse(raw) as Partial<Persisted>) }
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
  const [state, setState] = useState<Persisted>(load)
  const [menu, setMenu] = useState<Dish[]>([])
  const [menuStatus, setMenuStatus] = useState<AppState['menuStatus']>('loading')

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
    setMenuStatus('loading')
    api.menu().then((res) => { setMenu(res.dishes); setMenuStatus('ready') }).catch(() => setMenuStatus('error'))
  }, [])
  useEffect(reloadMenu, [reloadMenu])

  const signIn = useCallback(async (email: string, password: string) => {
    const res = await api.login(email, password)
    setState((s) => ({ ...s, token: res.accessToken, user: res.user }))
  }, [])

  const register = useCallback(async (name: string, email: string, password: string) => {
    const res = await api.register(name, email, password)
    setState((s) => ({ ...s, token: res.accessToken, user: res.user, favourites: [], intake: { day: today(), entries: [] } }))
  }, [])

  const signOut = useCallback(() => setState((s) => ({ ...initial, theme: s.theme, prefs: s.prefs })), [])

  const updateProfile = useCallback(async (patch: Partial<Profile>) => {
    const user = await api.updateProfile(patch)
    setState((s) => ({ ...s, user }))
  }, [])

  const toggleFavourite = useCallback((dishId: string) => {
    setState((s) => ({
      ...s,
      favourites: s.favourites.includes(dishId) ? s.favourites.filter((id) => id !== dishId) : [...s.favourites, dishId],
    }))
  }, [])

  const logIntake = useCallback((dish: Dish) => {
    const entry: IntakeEntry = { id: crypto.randomUUID(), dishId: dish.id, calories: dish.calories, at: Date.now() }
    setState((s) => ({ ...s, intake: { day: today(), entries: [...s.intake.entries, entry] } }))
    return entry
  }, [])

  const undoIntake = useCallback((entryId: string) => {
    setState((s) => ({ ...s, intake: { ...s.intake, entries: s.intake.entries.filter((e) => e.id !== entryId) } }))
  }, [])

  const setTheme = useCallback((theme: Theme) => setState((s) => ({ ...s, theme })), [])
  const setPref = useCallback((key: keyof Prefs, value: boolean) => setState((s) => ({ ...s, prefs: { ...s.prefs, [key]: value } })), [])

  const value = useMemo<AppState>(() => {
    const consumed = state.intake.entries.reduce((sum, e) => sum + e.calories, 0)
    const goal = state.user?.calorieGoal ?? 2000
    return {
      ...state, menu, menuStatus, consumed, remaining: goal - consumed,
      signIn, register, signOut, updateProfile, toggleFavourite, logIntake, undoIntake, setTheme, setPref, reloadMenu,
    }
  }, [state, menu, menuStatus, signIn, register, signOut, updateProfile, toggleFavourite, logIntake, undoIntake, setTheme, setPref, reloadMenu])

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
