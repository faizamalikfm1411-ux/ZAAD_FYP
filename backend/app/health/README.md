# Calorie budget and "I ate this" (S2-KF-12)
Pure Python, standard library only. See docstring in calorie.py. Viewing never changes intake; only confirm_consumed() does.
confirm/undo are idempotent per confirmation_id. Diet-flag thresholds are placeholders pending review.
Run: pytest backend -q
