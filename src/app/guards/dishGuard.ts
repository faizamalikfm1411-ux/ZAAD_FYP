import type { Dish, Profile } from '../../lib/api'

export function requestedDishAfterProfile(profile: Profile, requestedDish: Dish | undefined) {
  if (!requestedDish || !profile.profileComplete) return undefined
  return requestedDish
}
