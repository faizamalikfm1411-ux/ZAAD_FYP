import { asset } from './asset'

export type Category = 'pakistani' | 'fast-food' | 'desserts'
export type DietType = 'weight-loss' | 'muscle-gain' | 'maintenance' | 'diabetic' | 'heart-healthy'
export type CanonicalDietType = 'weight_loss' | 'muscle_gain' | 'maintenance' | 'diabetic_friendly' | 'heart_healthy'

export type Dish = {
  id: string
  name: string
  nameUr: string
  description: string
  descriptionUr: string
  category: Category
  price: number
  calories: number
  protein: number
  carbs: number
  fat: number
  fiber?: number
  sugar?: number
  prepMinutes: number
  ingredients: string[]
  ingredientsUr?: string[]
  allergens: string[]
  traceFlags?: string[]
  image: string
  modelUrl: string
  hasAR: boolean
}

export type Profile = {
  id: string
  name: string
  email: string
  phone?: string
  profileComplete: boolean
  language: string
  allergens: string[]
  dietType: DietType
  calorieGoal: number
  /** Dishes the account liked before (taste memory, FR-MEM-04..06). Empty for a new user. */
  tasteHistory?: string[]
}

export type AuthResponse = { accessToken: string; user: Profile }

export type AllergyCheckResponse = {
  dishId: string
  status: 'SAFE' | 'CAUTION' | 'DANGER' | 'UNAVAILABLE'
  reasons?: string[]
  matches?: Array<{ allergenId: string; ingredient?: string; term?: string }>
  ingredients?: Array<{ ingredient: string; risk: string; allergenIds: string[] }>
}

export type IntakeTodayResponse = {
  dailyGoal: number
  consumedTotal: number
  remaining: number
  entries: Array<{ confirmationId: string; dishId: string; calories: number }>
}

export type IntakeEvaluateResponse = {
  dishId: string
  status: 'FITS' | 'OVER_BUDGET' | 'UNAVAILABLE'
  remaining: number
  remainingAfter: number | null
  consumedTotal: number
  flags: string[]
}

export type IntakeConfirmResponse = IntakeTodayResponse & { applied: boolean }

export type AriaDishCard = { dishId: string; reason: string }

export type AriaMessageResponse = {
  reply: string
  dishIds: string[]
  dishCards?: AriaDishCard[]
}

export type AriaProactiveResponse = {
  status?: string
  daypart?: string
  hunger?: number | null
  greeting?: string
  greetingMode?: string
  message: string
  dishCards: AriaDishCard[]
}

export type CanonicalProfileOut = {
  allergenIds: string[]
  calorieGoal: number | null
  dietType: CanonicalDietType | string | null
  language: 'en' | 'ur' | string
  profileComplete: boolean
  updatedAt?: string
}

export type CanonicalDishOut = {
  id: string
  name: { en: string; ur: string }
  description: { en: string; ur: string }
  category: string
  ingredients?: string[]
  ingredientsUr?: string[]
  allergenIds?: string[]
  traceFlags?: string[]
  nutrition?: {
    caloriesKcal?: number
    proteinG?: number
    carbsG?: number
    fatG?: number
    fiberG?: number
    sugarG?: number
  }
  price?: number
  prepMinutes?: number
  thumbnailUrl?: string
  posterUrl?: string
  glbUrl?: string
}

export const isLiveApi = import.meta.env.VITE_ENABLE_MOCKS === 'false'
export const apiBaseUrl = (import.meta.env.VITE_API_URL || '').trim().replace(/\/$/, '')

const ARIA_TIMEOUT_MS = 3000

const DIET_TO_CANONICAL: Record<DietType, CanonicalDietType> = {
  'weight-loss': 'weight_loss',
  'muscle-gain': 'muscle_gain',
  maintenance: 'maintenance',
  diabetic: 'diabetic_friendly',
  'heart-healthy': 'heart_healthy',
}

const DIET_FROM_CANONICAL: Record<string, DietType> = {
  weight_loss: 'weight-loss',
  muscle_gain: 'muscle-gain',
  maintenance: 'maintenance',
  diabetic_friendly: 'diabetic',
  heart_healthy: 'heart-healthy',
  'weight-loss': 'weight-loss',
  'muscle-gain': 'muscle-gain',
  diabetic: 'diabetic',
  'heart-healthy': 'heart-healthy',
}

export function toCanonicalDietType(diet: DietType | string | undefined): CanonicalDietType {
  if (!diet) return 'maintenance'
  return DIET_TO_CANONICAL[diet as DietType] ?? (diet in DIET_FROM_CANONICAL ? (diet as CanonicalDietType) : 'maintenance')
}

export function fromCanonicalDietType(diet: string | null | undefined): DietType {
  if (!diet) return 'maintenance'
  return DIET_FROM_CANONICAL[diet.toLowerCase()] ?? 'maintenance'
}

export function fromCanonicalCategory(category: string | undefined): Category {
  const c = (category ?? '').trim().toLowerCase()
  if (c.includes('dessert')) return 'desserts'
  if (c.includes('fast')) return 'fast-food'
  return 'pakistani'
}

function isPlaceholderUrl(url: string | undefined): boolean {
  if (!url) return true
  const trimmed = url.trim()
  if (!trimmed) return true
  return /^https?:\/\/example\.com\b/i.test(trimmed)
}

const FALLBACK_IMAGES: Record<Category, string> = {
  pakistani: '/dishes/chicken-biryani.png',
  'fast-food': '/dishes/classic-cheese-burger.png',
  desserts: '/dishes/gulab-jamun.png',
}

function pickFallbackImage(id: string, category: Category): string {
  const key = id.toLowerCase()
  if (key.includes('pizza')) return asset('/dishes/pepperoni-pizza.png')
  if (key.includes('burger')) return asset('/dishes/classic-cheese-burger.png')
  if (key.includes('biryani')) return asset('/dishes/chicken-biryani.png')
  if (key.includes('karahi') || key.includes('curry')) return asset('/dishes/chicken-karahi.jpg')
  if (key.includes('salad') || key.includes('bowl')) return asset('/dishes/green-salad-bowl.png')
  if (key.includes('gulab') || key.includes('jamun')) return asset('/dishes/gulab-jamun.png')
  return asset(FALLBACK_IMAGES[category])
}

export function mapCanonicalDish(item: CanonicalDishOut): Dish {
  const category = fromCanonicalCategory(item.category)
  const rawImage = item.posterUrl || item.thumbnailUrl
  const image = isPlaceholderUrl(rawImage) ? pickFallbackImage(item.id, category) : rawImage!
  const modelUrl = isPlaceholderUrl(item.glbUrl) ? '' : item.glbUrl!.trim()
  const ingredients = Array.isArray(item.ingredients) ? item.ingredients : []
  const ingredientsUr = Array.isArray(item.ingredientsUr) && item.ingredientsUr.length ? item.ingredientsUr : undefined
  const nameEn = item.name?.en?.trim() || item.id
  const nameUr = item.name?.ur?.trim() || nameEn
  const descEn = item.description?.en?.trim() || ''
  const descUr = item.description?.ur?.trim() || descEn
  return {
    id: item.id,
    name: nameEn,
    nameUr,
    description: descEn,
    descriptionUr: descUr,
    category,
    price: item.price ?? 0,
    calories: item.nutrition?.caloriesKcal ?? 0,
    protein: item.nutrition?.proteinG ?? 0,
    carbs: item.nutrition?.carbsG ?? 0,
    fat: item.nutrition?.fatG ?? 0,
    fiber: item.nutrition?.fiberG,
    sugar: item.nutrition?.sugarG,
    prepMinutes: item.prepMinutes ?? 15,
    ingredients,
    ingredientsUr,
    allergens: Array.isArray(item.allergenIds) ? item.allergenIds : [],
    traceFlags: Array.isArray(item.traceFlags) ? item.traceFlags : [],
    image,
    modelUrl,
    hasAR: ingredients.length > 0,
  }
}

export function mapCanonicalProfile(raw: CanonicalProfileOut, identity: { email: string; name?: string }): Profile {
  const fallbackName = identity.name?.trim() || identity.email.split('@')[0] || 'Customer'
  return {
    id: identity.email || 'live-user',
    name: fallbackName,
    email: identity.email,
    profileComplete: Boolean(raw.profileComplete),
    language: raw.language?.startsWith('ur') ? 'ur' : 'en',
    allergens: Array.isArray(raw.allergenIds) ? raw.allergenIds : [],
    dietType: fromCanonicalDietType(raw.dietType),
    calorieGoal: typeof raw.calorieGoal === 'number' && raw.calorieGoal > 0 ? raw.calorieGoal : 2000,
    tasteHistory: [],
  }
}

let authToken: string | null = null
let cachedIdentity: { email: string; name?: string } = { email: '' }
let unauthorizedHandler: (() => void) | null = null

export function setUnauthorizedHandler(handler: (() => void) | null) {
  unauthorizedHandler = handler
}

export function setAuthToken(token: string | null, identity?: { email?: string; name?: string }) {
  authToken = token
  if (identity?.email) cachedIdentity = { email: identity.email, name: identity.name ?? cachedIdentity.name }
  if (!token) cachedIdentity = { email: '' }
}

export function getAuthToken() {
  return authToken
}

async function request<T>(url: string, init?: RequestInit & { timeoutMs?: number }): Promise<T> {
  const { timeoutMs = isLiveApi ? 45000 : undefined, ...fetchInit } = init ?? {}
  const tokenAtRequest = authToken
  const controller = timeoutMs ? new AbortController() : undefined
  const timer = timeoutMs ? window.setTimeout(() => controller?.abort(), timeoutMs) : undefined
  try {
    const headers: Record<string, string> = {
      ...(fetchInit.body ? { 'Content-Type': 'application/json' } : {}),
      ...(authToken ? { Authorization: `Bearer ${authToken}` } : {}),
      ...(fetchInit.headers as Record<string, string> | undefined),
    }
    const response = await fetch(url, {
      ...fetchInit,
      headers,
      signal: controller?.signal ?? fetchInit.signal,
    })
    if (!response.ok) {
      if (response.status === 401 && isLiveApi && authToken && tokenAtRequest === authToken) {
        authToken = null
        unauthorizedHandler?.()
      }
      const body = await response.json().catch(() => ({}))
      const parsed = body as { message?: string; detail?: string; code?: string }
      throw new Error(parsed.message ?? parsed.detail ?? `Request failed: ${response.status}`)
    }
    if (response.status === 204) return undefined as T
    return (await response.json()) as Promise<T>
  } finally {
    if (timer !== undefined) window.clearTimeout(timer)
  }
}

const endpoint = (canonicalPath: string, mockPath: string) => (isLiveApi ? `${apiBaseUrl}${canonicalPath}` : mockPath)

const post = <T>(url: string, body: unknown, timeoutMs?: number) =>
  request<T>(url, { method: 'POST', body: JSON.stringify(body), timeoutMs })

export const api = {
  recordConsumption(dishId: string, key: string) {
    return request<{ stored: boolean }>(`${apiBaseUrl}/events`, {
      method: 'POST', headers: { 'Idempotency-Key': key },
      body: JSON.stringify({ type: 'consumed', dishId, occurredAt: new Date().toISOString() }),
    })
  },
  async login(email: string, password: string): Promise<AuthResponse> {
    if (!isLiveApi) return post<AuthResponse>('/api/v1/auth/login', { email, password })
    const auth = await post<{ token: string; profileComplete: boolean }>(`${apiBaseUrl}/auth/login`, { email, password })
    setAuthToken(auth.token, { email })
    let user: Profile
    if (auth.profileComplete) {
      const saved = await request<CanonicalProfileOut>(`${apiBaseUrl}/profile`, { cache: 'no-store' })
      user = mapCanonicalProfile(saved, { email })
    } else {
      user = mapCanonicalProfile(
        { allergenIds: [], calorieGoal: 2000, dietType: 'maintenance', language: 'en', profileComplete: false },
        { email },
      )
    }
    return { accessToken: auth.token, user }
  },

  async register(name: string, email: string, password: string): Promise<AuthResponse> {
    if (!isLiveApi) return post<AuthResponse>('/api/v1/auth/register', { name, email, password })
    const auth = await post<{ token: string; profileComplete: boolean }>(`${apiBaseUrl}/auth/register`, { email, password })
    setAuthToken(auth.token, { email, name })
    const user = mapCanonicalProfile(
      { allergenIds: [], calorieGoal: 2000, dietType: 'maintenance', language: 'en', profileComplete: auth.profileComplete },
      { email, name },
    )
    return { accessToken: auth.token, user }
  },

  async googleLogin(credential: string): Promise<AuthResponse> {
    if (!isLiveApi) return post<AuthResponse>('/api/v1/auth/google', { credential })
    const auth = await post<{ token: string; profileComplete: boolean; email: string; name?: string }>(
      `${apiBaseUrl}/auth/google`,
      { credential },
    )
    setAuthToken(auth.token, { email: auth.email, name: auth.name })
    let user: Profile
    if (auth.profileComplete) {
      const saved = await request<CanonicalProfileOut>(`${apiBaseUrl}/profile`, { cache: 'no-store' })
      user = mapCanonicalProfile(saved, { email: auth.email, name: auth.name })
    } else {
      user = mapCanonicalProfile(
        { allergenIds: [], calorieGoal: 2000, dietType: 'maintenance', language: 'en', profileComplete: false },
        { email: auth.email, name: auth.name },
      )
    }
    return { accessToken: auth.token, user }
  },

  forgotPassword: (email: string) =>
    isLiveApi ? Promise.reject(new Error('password_service_unavailable')) : post<{ sent: boolean }>('/api/v1/auth/forgot-password', { email }),

  changePassword: (current: string, next: string) =>
    isLiveApi ? Promise.reject(new Error('password_service_unavailable')) : post<{ changed: boolean }>('/api/v1/auth/change-password', { current, next }),

  async profile(): Promise<Profile> {
    if (!isLiveApi) return request<Profile>('/api/v1/profile/me')
    const saved = await request<CanonicalProfileOut>(`${apiBaseUrl}/profile`, { cache: 'no-store' })
    return mapCanonicalProfile(saved, cachedIdentity)
  },

  async updateProfile(patch: Partial<Profile>, current?: Profile | null): Promise<Profile> {
    if (!isLiveApi) {
      const saved = await request<Profile>('/api/v1/profile/me', { method: 'PUT', body: JSON.stringify(patch) })
      return {
        ...(current ?? {}),
        ...saved,
        ...patch,
        id: current?.id ?? saved.id,
        email: current?.email ?? saved.email,
      }
    }
    const merged = { ...(current ?? {}), ...patch }
    const payload = {
      allergenIds: merged.allergens ?? [],
      calorieGoal: merged.calorieGoal && merged.calorieGoal >= 1000 ? merged.calorieGoal : 2000,
      dietType: toCanonicalDietType(merged.dietType),
      language: merged.language?.startsWith('ur') ? 'ur' : 'en',
    }
    const saved = await request<CanonicalProfileOut>(`${apiBaseUrl}/profile`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    })
    return mapCanonicalProfile(saved, {
      email: merged.email || cachedIdentity.email,
      name: merged.name || cachedIdentity.name,
    })
  },

  async menu(): Promise<{ dishes: Dish[]; total: number; updatedAt?: string }> {
    if (!isLiveApi) return request<{ dishes: Dish[]; total: number }>('/api/v1/menu')
    const data = await request<{ updatedAt?: string; dishes: CanonicalDishOut[] }>(`${apiBaseUrl}/menu`, { cache: 'no-store' })
    const dishes = (data.dishes ?? []).map(mapCanonicalDish)
    return { dishes, total: dishes.length, updatedAt: data.updatedAt }
  },

  async dish(dishId: string): Promise<Dish> {
    if (!isLiveApi) return request<Dish>(`/api/v1/menu/${dishId}`)
    const data = await request<CanonicalDishOut>(`${apiBaseUrl}/dishes/${encodeURIComponent(dishId)}`, { cache: 'no-store' })
    return mapCanonicalDish(data)
  },

  async checkAllergy(dishId: string): Promise<AllergyCheckResponse | null> {
    if (!isLiveApi) return null
    return post<AllergyCheckResponse>(`${apiBaseUrl}/allergy/check`, { dishId })
  },

  async intakeToday(): Promise<IntakeTodayResponse | null> {
    if (!isLiveApi) return null
    return request<IntakeTodayResponse>(`${apiBaseUrl}/intake/today`, { cache: 'no-store' })
  },

  async evaluateIntake(dishId: string): Promise<IntakeEvaluateResponse | null> {
    if (!isLiveApi) return null
    return post<IntakeEvaluateResponse>(`${apiBaseUrl}/intake/evaluate`, { dishId })
  },

  async confirmIntake(dishId: string, idempotencyKey: string): Promise<IntakeConfirmResponse | null> {
    if (!isLiveApi) return null
    return post<IntakeConfirmResponse>(`${apiBaseUrl}/intake/confirm`, { dishId, idempotencyKey })
  },

  async undoIntake(idempotencyKey: string): Promise<IntakeTodayResponse | null> {
    if (!isLiveApi) return null
    return post<IntakeTodayResponse>(`${apiBaseUrl}/intake/undo`, { idempotencyKey })
  },

  async rules(): Promise<Record<string, unknown> | null> {
    if (!isLiveApi) return null
    return request<Record<string, unknown>>(`${apiBaseUrl}/rules`, { cache: 'no-store' })
  },

  async ariaMessage(
    message: string,
    language: string,
    inputMode: 'text' | 'voice' = 'text',
    hungerLevel?: number,
  ): Promise<AriaMessageResponse> {
    const lang: 'en' | 'ur' = language.startsWith('ur') ? 'ur' : 'en'
    if (!isLiveApi) {
      const res = await post<{ reply: string; dishIds?: string[]; dishCards?: AriaDishCard[] }>(
        endpoint('/aria/message', '/api/v1/aria/message'),
        { message, language: lang, inputMode },
        ARIA_TIMEOUT_MS,
      )
      const dishIds = res.dishIds ?? (res.dishCards ?? []).map((c) => c.dishId)
      return { reply: res.reply, dishIds, dishCards: res.dishCards }
    }
    const body = {
      message,
      inputMode,
      language: lang,
      ...(hungerLevel ? { hungerLevel } : {}),
    }
    const res = await post<{ reply: string; dishCards?: AriaDishCard[] }>(
      `${apiBaseUrl}/aria/message`,
      body,
      ARIA_TIMEOUT_MS,
    )
    const dishCards = Array.isArray(res.dishCards) ? res.dishCards : []
    return { reply: res.reply, dishIds: dishCards.map((c) => c.dishId), dishCards }
  },

  async ariaProactive(language: string, hungerLevel?: number): Promise<AriaProactiveResponse | null> {
    if (!isLiveApi) return null
    const lang: 'en' | 'ur' = language.startsWith('ur') ? 'ur' : 'en'
    const qs = new URLSearchParams({ language: lang, ...(hungerLevel ? { hungerLevel: String(hungerLevel) } : {}) })
    try {
      return await request<AriaProactiveResponse>(`${apiBaseUrl}/aria/proactive?${qs.toString()}`, {
        cache: 'no-store',
        timeoutMs: ARIA_TIMEOUT_MS,
      })
    } catch {
      return null
    }
  },
}
