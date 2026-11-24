# Safety banner sign-off (S2-KF-11)

**Reviewer:** Khansa Farooq (signs off the three banner states, plan Section 3)
**Reviewed:** `s2-hm-14-safety-banners` (S2-HM-14), `frontend/src/ui/SafetyBanner.tsx`, `DishDetailShell.tsx`, `en.json`, `ur.json`
**Requirements:** FR-ALG-04 to 07, FR-ALG-09, NFR-UI-02, 05, 09, NFR-SAFE-01

## Decision: NOT SIGNED OFF (3 blockers)

## Blockers

| # | Finding | Requirement | Fix | Owner |
|---|---|---|---|---|
| 1 | Banner result comes from `getDishSafety`, which only compares dish allergen tags with the profile. It ignores hidden names, Urdu ingredient text, trace flags and stale data, and says CAUTION for any dish that has an allergen. | FR-ALG-04 to 07, NFR-ARCH-01 | Use `evaluateDish` from the shared-rules engine (S2-FM-10 PR) | Hamna |
| 2 | No "data unavailable" state. `SafetyResult` has only SAFE, CAUTION, DANGER, so missing or stale data can show SAFE. | NFR-SAFE-01, SRS 2.7.2 | Add UNAVAILABLE with its own advisory text in English and Urdu; never show SAFE | Hamna |
| 3 | No disclaimer. There is no `disclaimer` string in `en.json` or `ur.json`, and none on the banner. | FR-ALG-09 | Show the disclaimer with every result, in both languages | Hamna, text from Khansa |

## Checked in code: OK

- Three states exist, each with a text label from `safety.<STATE>` in English and Urdu.
- DANGER uses `role="alert"`, shows a blocked message and a safe alternative, and the dish content is not rendered.
- CAUTION shows an "Acknowledge caution" button, and the dish content stays hidden until it is pressed (NFR-UI-09).
- Urdu strings exist for all three states, the messages, the alternative and the acknowledge button.

## Should fix (not blockers)

- The icon for SAFE is "?", which reads as a question. Use a check mark.
- CAUTION and DANGER both use "!" as the icon. The word differs, but use two different icons so the states differ without colour (NFR-UI-05).

## Still to check on screen (screenshots needed)

- [ ] SAFE, CAUTION, DANGER, UNAVAILABLE banners in English
- [ ] The same four in Urdu (right-to-left layout, Urdu font, no clipped text)
- [ ] Contrast of text on each banner colour is 4.5:1 or better (NFR-UI-02)
- [ ] The three states are told apart in a colour-blindness simulator
- [ ] The acknowledge button is at least 44 x 44 px (NFR-UI-07)
- [ ] The brand orange is not near any banner (plan Section 7.2)

Sign-off is given only when the three blockers are fixed and every box above is ticked.
