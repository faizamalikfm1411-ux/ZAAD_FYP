"""Prewritten ARIA wording in both languages (FR-FBK-10). The Urdu is a draft: a native speaker must check it."""

REPLY = {
    "en": {
        "with_dishes": "Here are some dishes that match your profile in the available data.",
        "no_dishes": "I could not find a dish to suggest right now. Please ask restaurant staff.",
        "safety_unavailable": (
            "Required ingredient or verification data is missing or incomplete right now, "
            "so I cannot confirm any dish. Please check with restaurant staff."
        ),
    },
    "ur": {
        "with_dishes": "دستیاب ڈیٹا کے مطابق یہ ڈشز آپ کے پروفائل سے ملتی ہیں۔",
        "no_dishes": "ابھی میں کوئی ڈش تجویز نہیں کر سکتا۔ براہِ کرم ریستوران کے عملے سے پوچھ لیں۔",
        "safety_unavailable": (
            "اس وقت ضروری اجزاء یا تصدیقی معلومات نامکمل ہیں، "
            "اس لیے میں کسی ڈش کی تصدیق نہیں کر سکتا۔ براہِ کرم ریستوران کے عملے سے پوچھ لیں۔"
        ),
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

# Verdict-specific deterministic detail appended for DANGER vs. UNAVAILABLE (FR-FBK-10).
# Preserves the allergen-name policy (never surfaces specific allergen names) and avoids any safety claim.
BLOCKED_DETAIL = {
    "DANGER": {
        "en": "This dish is blocked due to a confirmed concern for your profile.",
        "ur": "آپ کے پروفائل کے مطابق اس ڈش میں تصدیق شدہ حفاظتی خدشہ موجود ہے۔",
    },
    "UNAVAILABLE": {
        "en": "Required ingredient or verification data is missing or incomplete, so it cannot be treated as suitable.",
        "ur": "ضروری اجزاء یا تصدیقی معلومات نامکمل ہیں، اس لیے اسے موزوں قرار نہیں دیا جا سکتا۔",
    },
}


# One closing suggestion, added by the app (not the model) from the top-ranked SAFE dish (FR-REC-01, plan Week 13).
SUGGEST = {
    "en": "You might also like {name}.",
    "ur": "آپ کو {name} بھی پسند آ سکتی ہے۔",
}
