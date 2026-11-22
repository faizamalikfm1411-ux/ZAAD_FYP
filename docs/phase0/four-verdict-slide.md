# Four verdicts on one slide (Phase 0 gate, S2-KF-07)
Slide title: **What the customer sees for every dish**

| Verdict | When | Customer sees | Dish blocked? | Staff confirmation |
|---|---|---|---|---|
| SAFE (green) | No allergen match, no trace flag, data verified and current | Normal card, AR view allowed | No | No |
| CAUTION (amber) | No match, but a trace or cross-contact flag for one of the customer's allergens | Amber banner naming the allergen and trace | No | Yes |
| DANGER (red) | A match on the customer's allergen, by direct name, hidden name, Urdu name or the dish's allergen tag | Red banner, blocked-dish screen, safe alternative offered | **Yes** | No (blocked) |
| DATA UNAVAILABLE (grey) | Dish data missing, stale or unverified; no profile; unknown allergen id | "We can't check this dish" advisory, never SAFE | No | Yes |

Rules to read out: DANGER beats everything. UNAVAILABLE beats CAUTION and SAFE. The Guardian uses no AI. Python is authoritative; the browser copy must give the same answer on all 60 shared test cases or the build fails. Every banner uses an icon and a text label as well as colour (NFR-UI-02, 05, 09).
Speaker note: the SRS names three levels plus the data-unavailable advisory; this slide shows the advisory as the fourth state because the UI must design for it.
