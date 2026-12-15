# S4-HB-04 demo profile data

The data-only deliverable for `FR-MEM-07` is `backend/seed/demo_profile.test.json`. Its structure matches the five-session seed loader contract, including the profile, unique idempotency keys, event timestamps, and a language field for each session. The seed loader and memory implementation belong to the dependent owners and are not added here.

It contains five sessions with `viewed`, `selected`, `rejected`, and `consumed` events and includes two Urdu sessions. The available staging catalog contains only synthetic test dishes, so the fixture uses those catalog IDs and marks itself as test data. Replace them with verified live menu IDs when the dependent menu seed is available. Until then, real menu ID coverage and production SRS acceptance remain pending.
