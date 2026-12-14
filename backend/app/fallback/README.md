# Rule-Based Fallback Engine (`S4-FM-30`, `FR-FBK-04` to `10`)

Pure deterministic fallback evaluator using pre-loaded dish, profile, intake, and shared rules data with **no LLM and no network calls**.

## Relationship to Existing Code
- Reuses `app.guardian.evaluate_dish` and `app.health.calorie` (`new_session`, `evaluate_dish_budget`) directly — zero duplicated allergen or calorie logic (`NFR-ARCH-01`, `NFR-ARCH-02`).
- Complements Khansa's conversational ARIA fallback (`backend/app/aria/service.py` on `feat/aria-proactive`) by providing the dish-level red/amber/green/unavailable result specified by SRS `FR-FBK-05`–`FR-FBK-07`, `FR-FBK-08`, and `FR-FBK-10`, plus `build_fallback_log()` matching `POST /logs/fallback` (`FR-FBK-09`).
- **Pending native review:** Urdu strings in `engine.py` are drafts pending native Urdu speaker verification.
