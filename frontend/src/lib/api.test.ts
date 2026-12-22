import { describe, expect, it } from 'vitest'
import {
  fromCanonicalCategory,
  fromCanonicalDietType,
  mapCanonicalDish,
  mapCanonicalProfile,
  toCanonicalDietType,
} from './api'
import { formatIngredients } from './format'
import { mockDishes } from '../mocks/data'

describe('canonical backend contract mapping (PR #66)', () => {
  it('round-trips all five SRS diet types between frontend and backend enums', () => {
    expect(toCanonicalDietType('weight-loss')).toBe('weight_loss')
    expect(toCanonicalDietType('muscle-gain')).toBe('muscle_gain')
    expect(toCanonicalDietType('maintenance')).toBe('maintenance')
    expect(toCanonicalDietType('diabetic')).toBe('diabetic_friendly')
    expect(toCanonicalDietType('heart-healthy')).toBe('heart_healthy')

    expect(fromCanonicalDietType('weight_loss')).toBe('weight-loss')
    expect(fromCanonicalDietType('muscle_gain')).toBe('muscle-gain')
    expect(fromCanonicalDietType('maintenance')).toBe('maintenance')
    expect(fromCanonicalDietType('diabetic_friendly')).toBe('diabetic')
    expect(fromCanonicalDietType('heart_healthy')).toBe('heart-healthy')
  })

  it('maps SRS cuisine categories cleanly', () => {
    expect(fromCanonicalCategory('Pakistani Food')).toBe('pakistani')
    expect(fromCanonicalCategory('Fast Food')).toBe('fast-food')
    expect(fromCanonicalCategory('Desserts')).toBe('desserts')
  })

  it('maps canonical DishOut and filters example.com placeholder URLs', () => {
    const mapped = mapCanonicalDish({
      id: 'test-slice-rice-bowl',
      name: { en: 'Rice Bowl', ur: 'رائس باؤل' },
      description: { en: 'Steamed rice bowl', ur: 'چاول کا باؤل' },
      category: 'Pakistani Food',
      ingredients: ['rice', 'chicken'],
      allergenIds: [],
      nutrition: { caloriesKcal: 450, proteinG: 28, carbsG: 54, fatG: 12 },
      posterUrl: 'https://example.com/poster.jpg',
      glbUrl: 'https://example.com/test-slice-rice-bowl.glb',
    })
    expect(mapped.calories).toBe(450)
    expect(mapped.category).toBe('pakistani')
    expect(mapped.modelUrl).toBe('')
    expect(mapped.image).not.toContain('example.com')

    const withRealGlb = mapCanonicalDish({
      id: 'dish-burger',
      name: { en: 'Classic Burger', ur: 'کلاسک برگر' },
      description: { en: 'Beef burger', ur: 'بیف برگر' },
      category: 'Fast Food',
      ingredients: ['beef', 'wheat bun'],
      allergenIds: ['gluten'],
      nutrition: { caloriesKcal: 570 },
      glbUrl: '/models/burger_classic.glb',
    })
    expect(withRealGlb.modelUrl).toBe('/models/burger_classic.glb')
  })

  it('maps canonical ProfileOut to frontend Profile', () => {
    const profile = mapCanonicalProfile(
      {
        allergenIds: ['dairy', 'gluten'],
        calorieGoal: 1000,
        dietType: 'weight_loss',
        language: 'en',
        profileComplete: true,
      },
      { email: 'profile_a@example.com' },
    )
    expect(profile.allergens).toEqual(['dairy', 'gluten'])
    expect(profile.dietType).toBe('weight-loss')
    expect(profile.calorieGoal).toBe(1000)
    expect(profile.name).toBe('profile_a')
    expect(profile.profileComplete).toBe(true)
  })

  it('provides localized Urdu ingredients for dishes when Urdu is selected (SRS FR-MENU-20)', () => {
    const karahi = mockDishes.find((d) => d.id === 'chicken-karahi')!
    expect(formatIngredients(karahi, 'en')).toBe('Chicken, Tomato, Ginger, Garlic, Green chilli, Oil, Coriander')
    expect(formatIngredients(karahi, 'ur')).toBe('چکن، ٹماٹر، ادرک، لہسن، ہری مرچ، تیل، دھنیا')
    for (const dish of mockDishes) {
      if (dish.ingredients.length > 0) {
        expect(dish.ingredientsUr?.length).toBe(dish.ingredients.length)
      }
    }
  })
})
