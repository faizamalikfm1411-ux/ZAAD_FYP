# S4-HB-02 bilingual fallback messages

`shared/rules/fallback-messages.json` is the single UTF-8 data deliverable beside the shared safety rules. It contains the requested safe-dish suggestion, calorie reply, and unknown-question responses, plus explicit allergen, cross-contact, missing-data, over-budget and within-budget variants. No loader, engine, endpoint, or timeout implementation is added.

## Consumer contract

- `schemaVersion`: 1. `languages`: `en`, `ur`.
- `messages` maps stable message IDs to `parameters`, `en`, and `ur`.
- Placeholders use `{parameter_name}`. Both translations must have exactly the declared parameters. Values are plain text, never HTML.
- `dish_name` and `allergen_name` must be localized from verified dish/rules data. Numeric values come from the deterministic calorie evaluation, not the language model. `remaining_calories` is the budget before the dish; `remaining_after` is the evaluated budget after it.
- Only select `suggest_safe_dish` for a verified SAFE candidate. Select `safe_within_budget` only when safety is SAFE and calorie evaluation is within budget. Missing data must use the corresponding unavailable message. Allergy danger takes priority over calorie results. CAUTION must not be presented as SAFE.
- Selection, placeholder formatting, sanitization, caching, 3-second timeout, logging, and red/amber/green UI are downstream responsibilities. This file performs no computation or network requests and does not record intake.

## SRS and review

The task card calls this FR-FBK-10. The supplied `SRS(new) (3).docx` lists FR-FBK-01 through FR-FBK-09 in section 4.11, with no explicit FR-FBK-10 entry. These texts support that fallback flow without asserting that the entire fallback engine is implemented.

Reviewer: Khansa Farooq. Urdu wording and consumer-contract compatibility still require team review. No original shared rules or teammate engine code was modified.

## Validation

Run `python -m pytest shared/rules/test_fallback_messages.py -q`. Checks cover required message coverage, unique JSON keys, bilingual completeness, matching placeholders, Urdu script, and nonempty sample rendering. Passing these checks verifies the data contract, not live engine integration.
