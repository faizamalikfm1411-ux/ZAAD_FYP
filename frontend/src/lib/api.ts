export type Dish = {
  id: string
  name: string
  nameUr: string
  description: string
  descriptionUr: string
  category: string
  calories: number
  allergens: string[]
  thumbnail: string
  modelUrl: string
}

export type Profile = {
  id: string
  name: string
  email: string
  profileComplete: boolean
  language: string
  allergens: string[]
  dietType: string
  calorieGoal: number
}

async function getJson<T>(url: string): Promise<T> {
  const response = await fetch(url)
  if (!response.ok) throw new Error(`Request failed: ${response.status}`)
  return response.json() as Promise<T>
}

export const api = {
  profile: () => getJson<Profile>('/api/v1/profile/me'),
  completeProfile: () => fetch('/api/v1/profile/complete', { method: 'POST' }).then((response) => {
    if (!response.ok) throw new Error(`Request failed: ${response.status}`)
    return response.json() as Promise<Profile>
  }),
  menu: () => getJson<{ dishes: Dish[]; total: number }>('/api/v1/menu'),
}
