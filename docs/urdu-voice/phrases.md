# Urdu voice test phrases (S1-KF-06, scores the S1-HM-07 test)
DRAFT: the Urdu text is Claude's draft and must be read by a native Urdu speaker before use (register #43).
Each phrase is spoken once per phone, in `ur-PK`, in a quiet room, on the test screen. Record the result in `results-template.csv`.

| ID | Urdu (say this) | Meaning | Why it matters |
|---|---|---|---|
| P01 | مجھے دودھ سے الرجی ہے | I am allergic to dairy | Allergen profile (FR-PROF) |
| P02 | مجھے مونگ پھلی سے الرجی ہے | I am allergic to peanuts | Allergen word the Guardian must understand |
| P03 | مجھے انڈوں سے الرجی ہے | I am allergic to eggs | Allergen word |
| P04 | بریانی دکھائیں | Show biryani | Dish request |
| P05 | مٹھائی دکھائیں | Show desserts | Category request |
| P06 | اس میں کیا کیا ہے | What is in this | Ingredient question |
| P07 | اس میں کتنی کیلوریز ہیں | How many calories are in this | Calorie question |
| P08 | کیا یہ میرے لیے محفوظ ہے | Is this safe for me | Safety question (ARIA must not answer it itself) |
| P09 | میں نے یہ کھا لیا | I ate this | "I ate this" confirm (FR-HLT-06) |
| P10 | مجھے بھوک لگی ہے | I am hungry | Hunger level (FR-REC-06) |
| P11 | کوئی ہلکی چیز بتائیں | Suggest something light | Recommendation |
| P12 | واپس جائیں | Go back | Navigation |

## Scoring one phrase
- **exact**: the transcript is the phrase, ignoring spaces and punctuation.
- **partial**: the key word is right (the allergen, dish or action) but other words are wrong.
- **wrong**: a transcript appears but the key word is wrong.
- **none**: nothing recognised, or an error.

## Per phone also record
Phone model, OS and version, browser and version, whether the test screen found speech recognition (`sr_supported`), and whether the browser has an Urdu text-to-speech voice (`tts_ur_supported`, check in the browser or device voices list; ARIA speaks dish introductions, FR-VCE-09).
Test at least 3 phones, with at least one Android Chrome and one iPhone.

## Verdict rule (placeholder, register #42)
- A phone is **OK** if speech recognition exists, at least 60% of phrases are exact, and at least 80% are exact or partial.
- Overall **SUPPORTED** if every tested phone is OK. **PARTIAL** if at least one is OK and at least one is not. **UNSUPPORTED** if none is OK. **INCOMPLETE** if fewer than 3 phones were tested.
- PARTIAL or UNSUPPORTED means FR-VCE-08 applies on the affected devices: continue in Urdu by touch and text, and tell the customer once. `useVoice` must detect support on the device and switch itself.
