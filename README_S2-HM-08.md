# Task S2-HM-08 · Figma component library (EN/UR), sign-in and onboarding screens

**Deliverable:** Published library; screens 2–5 done
**Assignee:** Sara Amin · **Depends on:** S1-HM-04 (PR #33) · **Estimate:** 8 h
**Figma:** Zaad_Design_File → page **"S2-HM-08 · Library + sign-in/onboarding"**

---

## 1. Component library

The library is built on the S1-HM-04 tokens, so every component supports Light and Dark mode.

| Figma page | Components |
|---|---|
| **Components** | Button (60 variants), Input Field (12 + error message), Checkbox, Radio, Toggle, Chip, Tag, Status Badge, Count Badge, Icon Button, Menu Item, Action Menu, Table (header, cell, row), Product Card, Accordion, Social Button (Google / Facebook / Apple) |
| **App Components** | Icon set (35 icons), Bottom Nav, Allergen Banner (SAFE / CAUTION / DANGER), Dish Card, Search Bar, ARIA Button, Settings Row, Segmented Control (English / اردو) |

**To publish:** Assets panel → Library icon (📖) → **Publish**. ☐ Done on: ______

## 2. Screens (sign-in + onboarding)

| # | Screen | EN | UR |
|---|---|---|---|
| 2 | Sign in | ✅ | ✅ |
| 3 | Create account / sign up | ✅ | — |
| 4 | Forgot password | ✅ | — |
| 5a | Onboarding: language | ✅ (bilingual) | — |
| 5b | Onboarding: allergens (10 from SRS Appendix C) | ✅ | ✅ |
| 5c | Onboarding: daily calorie goal (mandatory) + diet type | ✅ | — |

The Urdu frames demonstrate the right-to-left (RTL) layout: mirrored rows, right-aligned text, flipped arrows, a progress bar that fills from the right, and Noto Sans Arabic. The remaining screens are expected to switch the same way through i18n in development (S1-HM-02). **Agreed with:** ______ (add the name, or remove this line if every screen must be in Urdu).

> "Screens 2–5" was read as sign-in, sign-up, forgot password and onboarding. Check this against the Sprint Plan numbering.

## 3. Evidence

- `S2-HM-08_screens_EN_UR.png`: all screens above (screenshot of the Figma evidence page)
- Figma page "S2-HM-08 · Library + sign-in/onboarding"
- PR: ______

## Update · 11 Dec 2026

**All auth and onboarding screens now exist in English *and* Urdu.** The 6 Urdu screens added are on the ZAAD App page, Urdu · RTL row:

| Screen | English | Urdu |
|---|---|---|
| 01 Language | ✅ | ✅ new: Urdu title, Urdu pre-selected |
| 02 Allergens | ✅ | ✅ |
| 03 Goal & diet | ✅ | ✅ new |
| Create account | ✅ | ✅ new |
| Sign in | ✅ | ✅ |
| Forgot password | ✅ | ✅ new |
| Change password | ✅ | ✅ new |
| Log out | ✅ | ✅ new |

The Urdu screens are translated, use Noto Sans Arabic, have a mirrored layout, and have back arrows pointing right.

**Food photos** (Unsplash, free licence) were added to 01 Language, Forgot password and Change password, in both languages. Create account, Sign in and Goal have no spare height, so they have no photo; every screen stays 390 × 844.

**Library:** the component library (59 components) is published from Zaad_Design_File (Assets → Libraries → This file → Publish). A screenshot of the published library is attached in ClickUp.

**Evidence:** the screenshot `S2-HM-08_screens_EN_UR.png` is from 26 Nov. Export a new PNG of the Urdu row from Figma to show the added screens.
