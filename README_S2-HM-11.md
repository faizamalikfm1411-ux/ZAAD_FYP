# Task S2-HM-11 · Figma: home, greeting, profile edit, three banners, blocked dish

**Deliverable:** Frames EN/UR; colour-blind check
**Assignee:** Sara Amin · **Depends on:** S2-HM-08 · **Estimate:** 4 h
**Figma:** Zaad_Design_File → page **"S2-HM-11 · Home, greeting, profile, banners"**

---

## 1. Frames

| Frame | EN | UR | Based on |
|---|---|---|---|
| Home / main menu | ✅ | ✅ | Wireframes, SRS §3.1 |
| **Greeting**, returning customer | ✅ | ✅ | FR-PROF-07/08: ARIA greets by name, recalls allergens, goal, language and taste memory |
| **Profile edit** | ✅ | — | Use case 4: shows stored values (name, allergens, calorie goal, diet type, language) |
| Profile edit, **invalid update** | ✅ | — | Use case 4: invalid goal rejected, existing profile kept, error shown |
| Three allergen banners: SAFE / CAUTION / DANGER | ✅ | ✅ | NFR-UI-02 (colour + icon + text) |
| **Blocked dish** (DANGER) with safe alternative | ✅ | ✅ | Must be acknowledged ("I understand") before continuing |

## 2. Colour-blind check: PASS

All three banner states pass WCAG contrast in Light and Dark:
- text ≥ 4.5:1;
- icon ≥ 3:1.

They pass under normal vision, protanopia, deuteranopia, tritanopia and achromatopsia. Each state also has a unique icon (shield, triangle, octagon) and word, so it never relies on colour alone.

The first run of the test failed, and the colour tokens were fixed in S1-HM-04 (PR #33). These files show the passing result:
- `S2-HM-11_colourblind_light.png`
- `S2-HM-11_colourblind_dark.png`
- `S2-HM-11_colourblind_test_output.txt`

## 3. Evidence

- `S2-HM-11_screens_EN_UR.png`: all frames (screenshot of the Figma evidence page)
- Colour-blind files listed in §2
- PR: ______

## 4. Note for S2-HM-14 (whoever builds the banner in code)

The S2-HM-14 deliverable says **CAUTION** needs acknowledgement. In these frames, acknowledgement ("I understand") is on the **DANGER / blocked-dish** screen. Confirm with the team which states need it. If CAUTION does, add the same "I understand" button to the CAUTION banner in code.
