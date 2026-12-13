import type { Dish, Profile } from '../lib/api'
import { asset } from '../lib/asset'

/** Demo account used by the mock API (matches the Figma screens: Sara, Nuts + Dairy, 2,400 kcal). */
export const mockUser: Profile = {
  id: 'user-sara-01',
  name: 'Sara Amin',
  email: 'sara@example.com',
  phone: '+92 300 1234567',
  profileComplete: true,
  language: 'en',
  allergens: ['nuts', 'dairy'],
  dietType: 'maintenance',
  calorieGoal: 2400,
  // Returning user: ARIA remembers she liked Beef Biryani and the Grilled Chicken Bowl.
  tasteHistory: ['beef-biryani', 'grilled-chicken-bowl'],
}

/**
 * Menu categories follow the SRS (FR-MENU-05): Pakistani Food, Fast Food, Desserts.
 * "Light" is a separate calorie filter on Home, not a category.
 * Photos chicken-karahi.jpg and beef-nihari.jpg: Rimsha Noor on Unsplash (Unsplash licence).
 */
const d = (dish: Omit<Dish, 'modelUrl' | 'hasAR'> & { hasAR?: boolean }): Dish => ({
  hasAR: true,
  ...dish,
  modelUrl: asset(`models/${dish.id}.glb`),
  image: asset(dish.image),
})

export const mockDishes: Dish[] = [
  d({ id: 'chicken-biryani', name: 'Chicken Biryani', nameUr: 'چکن بریانی', category: 'pakistani', price: 950, calories: 720, protein: 38, carbs: 86, fat: 22, prepMinutes: 20,
    description: 'Fragrant basmati rice layered with spiced chicken.', descriptionUr: 'خوشبودار باسمتی چاول اور مصالحے دار چکن۔',
    ingredients: ['basmati rice', 'chicken', 'onion', 'tomato', 'biryani spices', 'mint', 'may contain traces of cashews (shared kitchen)'], allergens: [], image: '/dishes/chicken-biryani.png' }),
  d({ id: 'beef-biryani', name: 'Beef Biryani', nameUr: 'بیف بریانی', category: 'pakistani', price: 1050, calories: 780, protein: 41, carbs: 84, fat: 28, prepMinutes: 25,
    description: 'Slow-cooked beef biryani topped with crispy onions.', descriptionUr: 'کرکرے پیاز کے ساتھ آہستہ پکی بیف بریانی۔',
    ingredients: ['basmati rice', 'beef', 'fried onion', 'tomato', 'green chilli', 'biryani spices'], allergens: [], image: '/dishes/biryani-onions.png' }),
  d({ id: 'chicken-karahi', name: 'Chicken Karahi', nameUr: 'چکن کڑاہی', category: 'pakistani', price: 1400, calories: 650, protein: 46, carbs: 18, fat: 42, prepMinutes: 25,
    description: 'Wok-cooked chicken with tomato, ginger and green chilli.', descriptionUr: 'ٹماٹر، ادرک اور ہری مرچ کے ساتھ کڑاہی چکن۔',
    ingredients: ['chicken', 'tomato', 'ginger', 'garlic', 'green chilli', 'oil', 'coriander'], allergens: [], image: '/dishes/chicken-karahi.jpg' }),
  d({ id: 'beef-nihari', name: 'Beef Nihari', nameUr: 'بیف نہاری', category: 'pakistani', price: 1150, calories: 690, protein: 40, carbs: 14, fat: 48, prepMinutes: 15, hasAR: false,
    description: "Today's special. The restaurant hasn't shared the ingredient list yet.", descriptionUr: 'آج کی خاص ڈش۔ ریسٹورنٹ نے ابھی اجزاء کی فہرست نہیں دی۔',
    // No ingredient data: the Guardian returns UNAVAILABLE (never SAFE) for this dish.
    ingredients: [], allergens: [], image: '/dishes/beef-nihari.jpg' }),
  d({ id: 'chicken-malai-boti', name: 'Chicken Malai Boti', nameUr: 'چکن ملائی بوٹی', category: 'pakistani', price: 1250, calories: 610, protein: 44, carbs: 12, fat: 40, prepMinutes: 20,
    description: 'Creamy grilled chicken cubes with mild spices.', descriptionUr: 'ہلکے مصالحوں کے ساتھ کریمی گرل چکن بوٹی۔',
    ingredients: ['chicken', 'cream', 'ghee', 'cheese', 'ginger', 'garlic', 'white pepper'], allergens: ['dairy'], image: '/dishes/chicken-malai-boti.png' }),
  d({ id: 'pepperoni-pizza', name: 'Pepperoni Pizza', nameUr: 'پیپرونی پیزا', category: 'fast-food', price: 1250, calories: 520, protein: 22, carbs: 48, fat: 16, prepMinutes: 15,
    description: 'Thin crust with beef pepperoni and mozzarella.', descriptionUr: 'بیف پیپرونی اور موزریلا کے ساتھ پتلا کرسٹ۔',
    ingredients: ['wheat flour', 'tomato sauce', 'mozzarella', 'beef pepperoni', 'oregano'], allergens: ['gluten', 'dairy'], image: '/dishes/pepperoni-pizza.png' }),
  d({ id: 'margherita-pizza', name: 'Margherita Pizza', nameUr: 'مارگریٹا پیزا', category: 'fast-food', price: 1100, calories: 480, protein: 18, carbs: 52, fat: 14, prepMinutes: 15,
    description: 'Tomato, basil and mozzarella on a stone-baked base.', descriptionUr: 'ٹماٹر، تلسی اور موزریلا۔',
    ingredients: ['wheat flour', 'tomato sauce', 'mozzarella', 'basil', 'olive oil'], allergens: ['gluten', 'dairy'], image: '/dishes/pizza-board.png' }),
  d({ id: 'chicken-tikka-pizza', name: 'Chicken Tikka Pizza', nameUr: 'چکن تکہ پیزا', category: 'fast-food', price: 1350, calories: 560, protein: 28, carbs: 50, fat: 18, prepMinutes: 18,
    description: 'Tikka chicken, onion and peppers on a cheesy base.', descriptionUr: 'تکہ چکن، پیاز اور شملہ مرچ۔',
    ingredients: ['wheat flour', 'chicken tikka', 'mozzarella', 'onion', 'capsicum'], allergens: ['gluten', 'dairy'], image: '/dishes/pizza-paper.png' }),
  d({ id: 'double-cheeseburger', name: 'Double Cheeseburger', nameUr: 'ڈبل چیز برگر', category: 'fast-food', price: 850, calories: 480, protein: 30, carbs: 36, fat: 24, prepMinutes: 12,
    description: 'Two beef patties, cheddar, pickles and house sauce.', descriptionUr: 'دو بیف پیٹیز، چیڈر اور خاص ساس۔',
    ingredients: ['bun', 'wheat flour', 'beef patty', 'cheddar', 'pickles', 'sauce'], allergens: ['gluten', 'dairy', 'eggs'], image: '/dishes/double-cheeseburger.png' }),
  d({ id: 'classic-cheese-burger', name: 'Classic Cheese Burger', nameUr: 'کلاسک چیز برگر', category: 'fast-food', price: 690, calories: 610, protein: 28, carbs: 40, fat: 30, prepMinutes: 12,
    description: 'Grilled beef, cheese, lettuce and tomato.', descriptionUr: 'گرل بیف، چیز، سلاد پتہ اور ٹماٹر۔',
    ingredients: ['bun', 'wheat flour', 'beef patty', 'cheese', 'lettuce', 'tomato'], allergens: ['gluten', 'dairy'], image: '/dishes/classic-cheese-burger.png' }),
  d({ id: 'smoky-beef-burger', name: 'Smoky Beef Burger', nameUr: 'اسموکی بیف برگر', category: 'fast-food', price: 950, calories: 690, protein: 34, carbs: 42, fat: 36, prepMinutes: 14,
    description: 'Smoked beef patty with caramelised onion. Fried in a shared fryer.', descriptionUr: 'دھواں دار بیف پیٹی اور کیریملائزڈ پیاز۔',
    ingredients: ['bun', 'beef patty', 'caramelised onion', 'lettuce', 'may contain traces of sesame (shared fryer)'], allergens: ['gluten'], image: '/dishes/cheeseburger-bacon.png' }),
  d({ id: 'penne-arrabbiata', name: 'Penne Arrabbiata', nameUr: 'پینے اربیاٹا', category: 'fast-food', price: 990, calories: 430, protein: 14, carbs: 68, fat: 10, prepMinutes: 15,
    description: 'Penne in a spicy tomato and garlic sauce.', descriptionUr: 'تیکھی ٹماٹر اور لہسن کی چٹنی میں پینے۔',
    ingredients: ['penne pasta', 'tomato', 'garlic', 'red chilli', 'olive oil', 'parsley'], allergens: ['gluten'], image: '/dishes/penne-arrabbiata.png' }),
  d({ id: 'chicken-alfredo', name: 'Chicken Alfredo Pasta', nameUr: 'چکن الفریڈو پاستا', category: 'fast-food', price: 1150, calories: 740, protein: 36, carbs: 62, fat: 38, prepMinutes: 18,
    description: 'Fettuccine with grilled chicken in a creamy sauce.', descriptionUr: 'کریمی ساس میں گرل چکن کے ساتھ پاستا۔',
    ingredients: ['fettuccine', 'chicken', 'cream', 'butter', 'parmesan', 'garlic'], allergens: ['gluten', 'dairy'], image: '/dishes/pasta-plate.png' }),
  d({ id: 'green-salad-bowl', name: 'Green Salad Bowl', nameUr: 'گرین سلاد باؤل', category: 'fast-food', price: 1450, calories: 640, protein: 42, carbs: 48, fat: 16, prepMinutes: 10,
    description: 'Chicken breast, rice, greens and cherry tomatoes.', descriptionUr: 'چکن بریسٹ، چاول، سبزیاں اور چیری ٹماٹر۔',
    ingredients: ['chicken breast', 'basmati rice', 'cherry tomatoes', 'broccoli', 'olive oil', 'garlic', 'herbs'], allergens: [], image: '/dishes/green-salad-bowl.png' }),
  d({ id: 'chickpea-salad', name: 'Chickpea Salad', nameUr: 'چنے کا سلاد', category: 'pakistani', price: 750, calories: 380, protein: 16, carbs: 44, fat: 14, prepMinutes: 8,
    description: 'Chickpeas, cucumber, onion and lemon dressing.', descriptionUr: 'چنے، کھیرا، پیاز اور لیموں۔',
    ingredients: ['chickpeas', 'cucumber', 'onion', 'tomato', 'lemon', 'olive oil', 'chaat masala'], allergens: [], image: '/dishes/salad-red-bowl.png' }),
  d({ id: 'garden-veg-salad', name: 'Garden Veg Salad', nameUr: 'گارڈن ویج سلاد', category: 'fast-food', price: 650, calories: 220, protein: 6, carbs: 24, fat: 10, prepMinutes: 6,
    description: 'Seasonal vegetables with a light vinaigrette.', descriptionUr: 'موسمی سبزیاں اور ہلکی ڈریسنگ۔',
    ingredients: ['lettuce', 'carrot', 'cucumber', 'capsicum', 'olive oil', 'vinegar'], allergens: [], image: '/dishes/salad-veg.png' }),
  d({ id: 'grilled-chicken-bowl', name: 'Grilled Chicken Bowl', nameUr: 'گرل چکن باؤل', category: 'fast-food', price: 1200, calories: 560, protein: 48, carbs: 40, fat: 18, prepMinutes: 12,
    description: 'Grilled chicken, quinoa and roasted vegetables.', descriptionUr: 'گرل چکن، کینوا اور بھنی سبزیاں۔',
    ingredients: ['chicken', 'quinoa', 'zucchini', 'capsicum', 'olive oil', 'lemon'], allergens: [], image: '/dishes/bowl-veg-meat.png' }),
  d({ id: 'egg-avocado-bowl', name: 'Egg & Avocado Bowl', nameUr: 'انڈا اور ایووکاڈو باؤل', category: 'fast-food', price: 1100, calories: 470, protein: 22, carbs: 30, fat: 28, prepMinutes: 10,
    description: 'Boiled eggs, avocado, greens and seeds.', descriptionUr: 'ابلے انڈے، ایووکاڈو اور سبزیاں۔',
    ingredients: ['egg', 'avocado', 'spinach', 'cherry tomatoes', 'sesame seeds'], allergens: ['eggs', 'sesame'], image: '/dishes/bowl-veg-eggs.png' }),
  d({ id: 'gulab-jamun', name: 'Gulab Jamun', nameUr: 'گلاب جامن', category: 'desserts', price: 450, calories: 340, protein: 5, carbs: 52, fat: 12, prepMinutes: 5, hasAR: false,
    description: 'Warm milk dumplings in rose syrup.', descriptionUr: 'گلاب کے شیرے میں گرم گلاب جامن۔',
    ingredients: ['milk powder', 'flour', 'ghee', 'sugar syrup', 'cardamom', 'may contain traces of pistachio'], allergens: ['dairy', 'gluten'], image: '/dishes/gulab-jamun.png' }),
]
