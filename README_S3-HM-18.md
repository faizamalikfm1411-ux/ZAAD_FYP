# Task S3-HM-18 · Figma: ARIA chat, voice states, recommendation cards, permission states

**Assignee:** Sara Amin · **Reviewer:** Hamna Mushtaq · **Sprint:** 3 · **Estimate:** 4 h · **Depends on:** S3-HM-15
**Deliverable:** Frames for screens 19–21, English and Urdu.

**Figma:** Zaad_Design_File → page **"S3-HM-18 · ARIA, voice, permissions"**
https://www.figma.com/design/gSxlajYuldiOhoukmtXpkU/Zaad_Design_File?node-id=90-38

## Screens (9 states × English + Urdu RTL = 18 frames)

| # | Frame | What it shows |
|---|---|---|
| 16 | ARIA · first open | Greeting, short intro, 3 suggestion chips, composer |
| 17 | ARIA · thinking | User question + typing dots while ARIA answers |
| 18 | ARIA · recommendations | Recommendation cards: photo, **SAFE** badge, kcal, reason ("No nuts or dairy"), View dish; swipeable row; quick replies |
| 19 | ARIA · timeout (3 s) | No answer within 3 s: clear message, Try again, and a note that allergen results are **not affected** (matches S4-HM-22) |
| 20 | Voice · listening | Bottom sheet: pulsing mic, live transcript, Cancel / Done |
| 21 | Voice · processing | Spinner + final transcript, Cancel |
| 22 | Voice · not understood | Warning icon, Try again / Type instead |
| 23 | Permission · microphone blocked | Mic button disabled; card with 3 steps to allow, Type instead / Try again (no dead end) |
| 24 | Permission · camera blocked | Viewfinder shows "Camera is blocked"; Try camera again; dish-code entry stays available (no dead end) |

Row 1 is Light · English, row 2 is Urdu · RTL: Noto Sans Arabic, mirrored layout, back arrow pointing right, ARIA bubbles on the right.

## Design rules followed

- Built from the existing library: Button, Chip, Status Badge, icons and colour tokens (no hard-coded colours on new elements).
- **Brand vs safety colours (PR #33 rule):** the recommendation cards use the green SAFE badge only. There is no brand red or yellow in the card's safety area, and the "View dish" button is neutral.
- Every safety-related screen keeps the disclaimer "Advisory only. Confirm allergens with restaurant staff."
- Text sizes are 12 px minimum, and inputs are 14 px.
- Permission screens always offer another way forward (type instead / dish code), so there is no dead end (S4-HM-28 / S4-HM-25).

## Not included

- Dark theme copies of these 9 screens. They weren't asked for in this task, and the tokens support it, so they can be added with the Dark mode switch in a few minutes if the reviewer wants them.

## Evidence for the PR

Export from Figma: select the section **"Light · English"** → Export → PNG 1x, then the same for **"Urdu · RTL"**. Attach both PNGs and the Figma link above.
