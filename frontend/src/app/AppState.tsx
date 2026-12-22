import { useMenuGuardian } from '../safety/useMenuGuardian'
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { api, apiBaseUrl, isLiveApi, setAuthToken, setUnauthorizedHandler, type Dish, type IntakeTodayResponse, type Profile } from '../lib/api'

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
  safetyFor: ReturnType<typeof useMenuGuardian>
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
  logIntake: (dish: Dish, key: string) => Promise<IntakeEntry>
  undoIntake: (entryId: string) => Promise<void>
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

  const safetyFor = useMenuGuardian(menu, state.user, state.token)
  const intakeRevision = useRef(0)

  const applyIntake = useCallback((summary: IntakeTodayResponse, token: string | null) => {
    const entries = summary.entries.map((e) => ({
      id: e.confirmationId, dishId: e.dishId, calories: e.calories, at: Date.now(),
    }))
    setState((s) => s.token === token ? { ...s, intake: { day: today(), entries } } : s)
    return entries
  }, [])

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

  useEffect(() => {
    if (!isLiveApi || !state.token || !state.user?.profileComplete) return
    const revision = intakeRevision.current
    let active = true
    api.intakeToday().then((summary) => {
      if (active && summary && revision === intakeRevision.current) applyIntake(summary, state.token)
    }).catch(() => { /* Keep the last confirmed snapshot until the next successful read or write. */ })
    return () => { active = false }
  }, [state.token, state.user, applyIntake])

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

  const logIntake = useCallback(async (dish: Dish, key: string) => {
    if (isLiveApi) {
      const summary = await api.confirmIntake(dish.id, key)
      if (!summary?.entries.some((e) => e.confirmationId === key && e.dishId === dish.id)) {
        throw new Error('Missing confirmed intake entry')
      }
      void api.recordConsumption(dish.id, key).catch(() => console.warn('Taste memory event unavailable'))
      intakeRevision.current++
      return applyIntake(summary, state.token).find((e) => e.id === key)!
    }
    const entry = { id: key, dishId: dish.id, calories: dish.calories, at: Date.now() }
    setState((s) => ({ ...s, intake: { day: today(), entries: [...s.intake.entries, entry] } }))
    return entry
  }, [applyIntake, state.token])

  const undoIntake = useCallback(async (entryId: string) => {
    if (isLiveApi) {
      const summary = await api.undoIntake(entryId)
      if (!summary || summary.entries.some((e) => e.confirmationId === entryId)) throw new Error('Undo unconfirmed')
      intakeRevision.current++
      applyIntake(summary, state.token)
      return
    }
    setState((s) => ({ ...s, intake: { ...s.intake, entries: s.intake.entries.filter((e) => e.id !== entryId) } }))
  }, [applyIntake, state.token])

  const setTheme = useCallback((theme: Theme) => setState((s) => ({ ...s, theme })), [])
  const setPref = useCallback((key: keyof Prefs, value: boolean) => setState((s) => ({ ...s, prefs: { ...s.prefs, [key]: value } })), [])

  const value = useMemo<AppState>(() => {
    const consumed = state.intake.entries.reduce((sum, e) => sum + e.calories, 0)
    const goal = state.user?.calorieGoal ?? 2000
    return {
      ...state, safetyFor, menu, menuStatus, consumed, remaining: goal - consumed,
      signIn, signInWithGoogle, register, signOut, updateProfile, toggleFavourite, logIntake, undoIntake, setTheme, setPref, reloadMenu,
    }
  }, [state, safetyFor, menu, menuStatus, signIn, signInWithGoogle, register, signOut, updateProfile, toggleFavourite, logIntake, undoIntake, setTheme, setPref, reloadMenu])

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
