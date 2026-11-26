# Safety banner copy: disclaimer, data-unavailable advisory, SAFE wording (S2-KF-11)

For Hamna to add to `en.json` and `ur.json`. Requirements: FR-ALG-09, NFR-SAFE-03, NFR-SAFE-01, SRS Appendix C (SAFE definition).
The Urdu is a draft written for review. A native Urdu speaker on the team must check it before it goes live (same rule as the rules file).

## 1. Disclaimer (show with every result, SAFE, CAUTION, DANGER and unavailable)

FR-ALG-09 asks for three points: results rest on manually entered ingredient data, they are advisory, and they do not guarantee safety from cross-contamination.

| Key | English | Urdu (draft) |
|---|---|---|
| `safetyDisclaimer` | Allergen results are advisory. They are based on ingredient data entered by the restaurant and do not guarantee protection from cross-contamination. If you have a serious allergy, check with restaurant staff before ordering. | الرجی کے نتائج صرف مشورے کے طور پر ہیں۔ یہ ریستوران کے درج کردہ اجزاء کے ڈیٹا پر مبنی ہیں اور کراس کنٹیمینیشن سے تحفظ کی ضمانت نہیں دیتے۔ اگر آپ کو شدید الرجی ہے تو آرڈر سے پہلے ریستوران کے عملے سے پوچھ لیں۔ |

## 2. Data-unavailable state (never SAFE)

For `evaluateDish` status `UNAVAILABLE` (missing, stale or unverified ingredient data, or no profile).

| Key | English | Urdu (draft) |
|---|---|---|
| `safety.UNAVAILABLE` | CHECK UNAVAILABLE | جانچ دستیاب نہیں |
| `safetyMessage.UNAVAILABLE` | We could not check {{name}} because its ingredient data is missing or out of date. Do not assume it is safe. Please ask restaurant staff. | {{name}} کے اجزاء کا ڈیٹا موجود نہیں یا پرانا ہے، اس لیے جانچ نہیں ہو سکی۔ اسے محفوظ نہ سمجھیں۔ براہِ کرم ریستوران کے عملے سے پوچھ لیں۔ |

Colour and icon: use a neutral grey (not green, amber or red) and a question-mark icon, so it cannot be mistaken for a result.

## 3. Change to the SAFE message

The current text, "{{name}} is safe for your profile.", says more than the SRS allows. Appendix C defines SAFE as "no match found in the available, verified ingredient data" and says it does not certify absence of cross-contact.

| Key | English | Urdu (draft) |
|---|---|---|
| `safetyMessage.SAFE` | No match found for your allergens in the available ingredient data for {{name}}. | دستیاب اجزاء کے ڈیٹا میں {{name}} میں آپ کی الرجی سے کوئی مطابقت نہیں ملی۔ |

## 4. Placement

- Show `safetyDisclaimer` directly under the banner, on the dish screen and on the blocked-dish screen.
- It stays visible without scrolling on a 360 px wide phone, at 12 px or larger (NFR-UI-06).
- It has no dismiss button.
