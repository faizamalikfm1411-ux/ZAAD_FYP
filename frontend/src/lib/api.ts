export type Category = 'pakistani' | 'fast-food' | 'desserts'
export type DietType = 'weight-loss' | 'muscle-gain' | 'maintenance' | 'diabetic' | 'heart-healthy'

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
  prepMinutes: number
  ingredients: string[]
  allergens: string[]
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

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...(init?.headers ?? {}) },
  })
  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    throw new Error((body as { message?: string }).message ?? `Request failed: ${response.status}`)
  }
  return response.json() as Promise<T>
}

const post = <T>(url: string, body: unknown) => request<T>(url, { method: 'POST', body: JSON.stringify(body) })

export type AuthResponse = { accessToken: string; user: Profile }

export const api = {
  login: (email: string, password: string) => post<AuthResponse>('/api/v1/auth/login', { email, password }),
  register: (name: string, email: string, password: string) => post<AuthResponse>('/api/v1/auth/register', { name, email, password }),
  forgotPassword: (email: string) => post<{ sent: boolean }>('/api/v1/auth/forgot-password', { email }),
  changePassword: (current: string, next: string) => post<{ changed: boolean }>('/api/v1/auth/change-password', { current, next }),
  profile: () => request<Profile>('/api/v1/profile/me'),
  updateProfile: (patch: Partial<Profile>) => request<Profile>('/api/v1/profile/me', { method: 'PUT', body: JSON.stringify(patch) }),
  menu: () => request<{ dishes: Dish[]; total: number }>('/api/v1/menu'),
  ariaMessage: (message: string, language: string) => post<{ reply: string; dishIds: string[] }>('/api/v1/aria/message', { message, language }),
}
