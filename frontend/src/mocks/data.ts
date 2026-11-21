export const mockUser = {
  id: 'user-hamna-01',
  name: 'Hamna Mushtaq',
  email: 'hamna@example.com',
  profileComplete: true,
  language: 'en',
  allergens: ['peanuts'],
  dietType: 'halal',
  calorieGoal: 2000,
}

export const mockDishes = [
  {
    id: 'dish-biryani',
    name: 'Chicken Biryani',
    nameUr: 'چکن بریانی',
    description: 'Fragrant basmati rice with spiced chicken.',
    descriptionUr: 'خوشبودار باسمتی چاول اور مصالحے دار چکن۔',
    category: 'Pakistani',
    calories: 640,
    allergens: [],
    thumbnail: '/icons/icon-192.png',
    modelUrl: '/models/chicken-biryani.glb',
  },
  {
    id: 'dish-kebab',
    name: 'Seekh Kebab',
    nameUr: 'سیخ کباب',
    description: 'Char-grilled minced beef with herbs and spices.',
    descriptionUr: 'جڑی بوٹیوں اور مصالحوں کے ساتھ بھنا ہوا قیمہ۔',
    category: 'Pakistani',
    calories: 420,
    allergens: [],
    thumbnail: '/icons/icon-192.png',
    modelUrl: '/models/seekh-kebab.glb',
  },
]
