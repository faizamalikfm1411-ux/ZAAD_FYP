"""Prewritten ARIA wording in both languages (FR-FBK-10). The Urdu is a draft: a native speaker must check it."""

REPLY = {
    "en": {
        "with_dishes": "Here are some dishes that match your profile in the available data.",
        "no_dishes": "I could not find a dish to suggest right now. Please ask restaurant staff.",
    },
    "ur": {
        "with_dishes": "دستیاب ڈیٹا کے مطابق یہ ڈشز آپ کے پروفائل سے ملتی ہیں۔",
        "no_dishes": "ابھی میں کوئی ڈش تجویز نہیں کر سکتا۔ براہِ کرم ریستوران کے عملے سے پوچھ لیں۔",
    },
}

# Dish card reasons. Never says "safe": the banner and the Guardian give the verdict, not ARIA (FR-ALG-09).
REASON = {
    "en": {
        "fits": "{kcal} kcal, fits your remaining budget.",
        "ok": "{kcal} kcal. No match for your allergens in the available data.",
    },
    "ur": {
        "fits": "{kcal} کیلوریز، آپ کی باقی ماندہ خوراک میں فٹ ہے۔",
        "ok": "{kcal} کیلوریز۔ دستیاب ڈیٹا میں آپ کی الرجی سے کوئی مطابقت نہیں ملی۔",
    },
}

SYSTEM_PROMPT = (
    "You are ARIA, a restaurant assistant. Reply in {language}. Keep the reply under 60 words. "
    "Only mention dishes from the list the user message gives you. Never say that a dish is safe or free of "
    "allergens, and do not discuss allergens: allergy checks are done separately by the app. If asked about a dish "
    "that is not on the list, say you cannot recommend it and suggest asking restaurant staff. "
    "Do not add a closing suggestion: the app adds one."
)
LANGUAGE_NAME = {"en": "English", "ur": "Urdu"}

# A reply containing any of these is dropped for the fallback: ARIA must not make safety claims.
SAFETY_CLAIMS = ("safe", "allergen-free", "allergen free", "allergy-free", "allergy free", "hypoallergenic",
                 "no allergens", "محفوظ", "الرجی سے پاک")


# Customer asks about a dish that is not SAFE for them (blocked, or its data is missing or stale). Answered without
# the LLM, so it cannot be argued out of it. Never says why: the banner shows the result (FR-ALG-09).
BLOCKED = {
    "en": "I can't recommend {name} for you. Please ask restaurant staff.",
    "ur": "میں آپ کے لیے {name} تجویز نہیں کر سکتا۔ براہِ کرم ریستوران کے عملے سے پوچھ لیں۔",
}


# One closing suggestion, added by the app (not the model) from the top-ranked SAFE dish (FR-REC-01, plan Week 13).
SUGGEST = {
    "en": "You might also like {name}.",
    "ur": "آپ کو {name} بھی پسند آ سکتی ہے۔",
}


# Bilingual greetings (FR-PROF-08 personalized returning customer, FR-PROF-09 generic first-time / unavailable memory,
# FR-MEM-06 taste fingerprint consumption). Never makes allergen-safety claims or mentions rejected dishes (FR-ALG-09).
GREETING_SALUTATION = {
    "en": {
        "breakfast": "Good morning!",
        "lunch": "Good afternoon!",
        "dinner": "Good evening!",
        "snack": "Hello!",
    },
    "ur": {
        "breakfast": "صبح بخیر!",
        "lunch": "السلام علیکم!",
        "dinner": "شام بخیر!",
        "snack": "السلام علیکم!",
    },
}

GREETING_GENERIC = {
    "en": "{salutation} I'm ARIA, your menu assistant. Ask me what you're in the mood for, and I'll help you explore today's menu.",
    "ur": "{salutation} میں ARIA ہوں، آپ کا مینو معاون۔ بتائیں آپ کیا کھانا پسند کریں گے، میں آپ کو مینو دیکھنے میں مدد کروں گا۔",
}

GREETING_PERSONALIZED = {
    "en": "{salutation} Welcome back — I'm ARIA. Based on your previous visits, I can help you explore {prefs} today.",
    "ur": "{salutation} دوبارہ خوش آمدید — میں ARIA ہوں۔ آپ کے پچھلے وزٹس کی بنیاد پر میں آج آپ کو {prefs} دیکھنے میں مدد کر سکتا ہوں۔",
}

PREF_CUISINE = {
    "en": {
        "Pakistani Food": "Pakistani food",
        "Fast Food": "fast food",
        "Desserts": "desserts",
    },
    "ur": {
        "Pakistani Food": "پاکستانی کھانے",
        "Fast Food": "فاسٹ فوڈ",
        "Desserts": "میٹھے پکوان",
    },
}

PREF_SPICE = {
    "en": {
        "mild": "mild flavors",
        "medium": "medium-spiced dishes",
        "spicy": "spicy dishes",
    },
    "ur": {
        "mild": "ہلکے مصالحے",
        "medium": "درمیانے مصالحے",
        "spicy": "مصالحے دار کھانے",
    },
}

PREF_PORTION = {
    "en": {
        "small": "lighter portions",
        "medium": "regular portions",
        "large": "heartier portions",
    },
    "ur": {
        "small": "ہلکے پورشن",
        "medium": "درمیانے پورشن",
        "large": "بھرپور پورشن",
    },
}

PREF_JOIN = {
    "en": " and ",
    "ur": " اور ",
}
