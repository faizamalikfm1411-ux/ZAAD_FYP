# ZAAD Database Schema Draft

**Task:** S1-FM-02  
**Status:** Draft - Pending Review  
**Prepared by:** Faiza  
**Last updated:** 2026-11-23

## 1. Overview

ZAAD uses MongoDB Atlas as its database. The initial schema draft defines three proposed application collections:

- `users`
- `profiles`
- `dishes`

These collections are based on the current backend Pydantic models in `backend/app/schemas.py`. All three collections (`users`, `profiles`, and `dishes`) have been created in MongoDB Atlas. The `users` and `profiles` collections contain test documents created during S2-FM-07 live API verification. The `dishes` collection contains three test dish documents seeded and verified during S2-FM-09. These are made-up test records, not verified restaurant data.

The following additional collections are planned but are not yet confirmed as implemented in Atlas:

- `intake`
- `taste_fingerprints`
- `events`

## 2. Collection: users

Stores user account information.

| Field | Type | Description |
|---|---|---|
| id | string | Unique user identifier |
| email | string | User email address |
| password_hash | string | Hashed user password |
| created_at | datetime | Account creation timestamp |

**Indexes:**
- Unique index on `email` (`email_1`), created by `stores.ensure_indexes()` and verified in Atlas on 23 November 2026.

## 3. Collection: profiles

Stores user preferences and dietary information.

| Field | Type | Description |
|---|---|---|
| user_id | string | Associated user identifier |
| allergen_ids | array of strings | User's allergen identifiers |
| calorie_goal | integer | User's calorie goal |
| diet_type | string | User's dietary preference |
| language | string | Preferred language: `en` or `ur` |
| profile_complete | boolean | Indicates whether profile setup is complete |
| updated_at | datetime | Last profile update timestamp |

**Indexes:**
- Unique index on `user_id` (`user_id_1`), created by `stores.ensure_indexes()` and verified in Atlas on 23 November 2026.

## 4. Collection: dishes

Stores restaurant menu information and AR-related asset references.

| Field | Type | Description |
|---|---|---|
| id | string | Unique dish identifier |
| name.en | string | English dish name |
| name.ur | string | Urdu dish name |
| description.en | string | English dish description |
| description.ur | string | Urdu dish description |
| ingredients | array of strings | Dish ingredients |
| ingredients_ur | array of strings | Urdu ingredient names in the same order as `ingredients`; empty when not translated |
| allergen_ids | array of strings | Allergen identifiers associated with the dish |
| trace_flags | array of strings | Possible cross-contamination indicators |
| nutrition | object | Nutritional information |
| nutrition.calories_kcal | float | Calories in kcal |
| nutrition.protein_g | float | Protein in grams |
| nutrition.carbs_g | float | Carbohydrates in grams |
| nutrition.fat_g | float | Fat in grams |
| nutrition.fiber_g | float | Dietary fiber in grams |
| nutrition.sugar_g | float | Sugar in grams |
| category | string | Dish category |
| spice_level | integer (optional) | Dish spice level, from 0 (mild) to 3 (very spicy) |
| thumbnail_url | string | Thumbnail image URL |
| poster_url | string | Poster image URL |
| glb_url | string | 3D model asset URL |
| lifecycle_state | string | Dish publication state: `draft` or `live` |
| updatedAt | datetime | Last dish update timestamp |

**Notes:**
- The Python model and database use `updated_at`. The API response uses `updatedAt`, mapped explicitly by the menu response conversion.
- `fiber_g` is required by FR-HLT-01.
- `ingredients_ur` supports FR-MENU-20. It must be empty or have the same number of entries as `ingredients`.
- `lifecycle_state` uses `draft` and `live`. Only live dishes are returned by `GET /menu` and `GET /dishes/{dish_id}`. Draft dishes return 404 from the dish endpoint.
- The lifecycle values are an implementation choice because the SRS does not specify their exact values.
- The three current dish documents are test data. Their nutritional and allergen values and asset URLs are not verified for real restaurant use.

**Indexes:**
- Unique index on `id` (`id_1`), created by `stores.ensure_indexes()` and verified in Atlas on 23 November 2026.

## 5. MongoDB Atlas M0 Notes
F
**Tier:** Free M0  
**Backups:** Off

**Database permissions:** Verified on 18 November 2026. A dedicated application user has the `readWrite` privilege on the `zaad` database, covering all collections. The database username is not documented in this public repository.

**Database state:** The `zaad` database and its `users`, `profiles`, and `dishes` collections were present in Atlas during verification on 23 November 2026. The `users` and `profiles` collections contain test records created during S2-FM-07 live API verification. The three application-level unique indexes (`users.email`, `profiles.user_id`, and `dishes.id`) were verified as Ready in Atlas. Three test dish documents were seeded into the `dishes` collection and verified in Atlas during S2-FM-09. The documents use made-up test values and are not approved restaurant data.

**Sample databases:** No `sample_*` databases were present during the inspection on 18 November 2026. The `sample_mflix` database was reported removed. The inspection confirms that no sample databases were present at that time, but does not establish whether all sample databases were previously loaded or removed.

### Network Access

- Development IPs are allowlisted in MongoDB Atlas.

### Remaining Risks and Security Considerations

- Render's outbound IP ranges are shared with other Render services in the same region. They restrict network access but do not uniquely isolate ZAAD.
- Render's outbound IP ranges may change and must be rechecked before the final demonstration.
- The Atlas network allowlist should be reviewed before the demonstration if the deployment arrangement changes.
- Database credentials must remain in Render environment variables (`MONGODB_URI`) and must never be committed to the repository or shared in chat.
- The application must use a dedicated database account with only the required read/write access to the `zaad` database and a strong, randomly generated password.

### Render Free-tier Operational Notes

**Official documentation reviewed:** 27 November 2026
**Documentation:** https://render.com/docs/free

The following limitations apply to the ZAAD Free Web Service:

- **Idle spin-down:** Render spins down a Free web service after 15 minutes without inbound traffic.
- **Cold start:** The service takes approximately one minute to start again when it receives a request after spinning down.
- **Measured cold start:** ZAAD's first `/health` request after at least 15 minutes of inactivity took 28.14 seconds. An immediate second request took 0.20 seconds. Both returned `status: ok`.
- **Ephemeral filesystem:** Local filesystem changes are lost when the service restarts, redeploys, or spins down. Persistent disks are not available on the Free plan.
- **Monthly instance hours:** Each workspace receives 750 Free instance hours per calendar month. Spun-down services do not consume these hours.
- **Unexpected restarts:** Render may restart a Free web service at any time.
- **HTTPS:** Managed TLS certificates are supported for Render web services.

**Operational consideration:** The Free plan is suitable for development and demonstration, but cold starts, ephemeral storage, and possible service restarts must be considered. ZAAD must not rely on local filesystem storage for persistent application data.

**Outbound IP documentation:** https://render.com/docs/outbound-ip-addresses

### Storage and Sample Data

- Initial observed storage usage at setup: 143.17 MB (historical).
- The `sample_mflix` sample database was reported removed after confirming it was not being used by the ZAAD team.
- Current logical size after S2-FM-07 test writes: not recorded in this update.
- The `zaad` database contains the three application collections; `users` and `profiles` contain test records.
- No `sample_*` databases were present during the inspection on 18 November 2026.

### Backup and Restore

- Atlas M0 backups are currently Off.
- Restore test ownership: S4-FM-21 (Faiza).

## 6. Open Questions

The following decisions require review before the schema is finalized:

1. **Nutrition fields:** The current implementation requires calories, protein, carbohydrates, fat, fiber, and sugar. Confirm whether these metrics and units satisfy the final nutrition requirements.

2. **Ingredient-level allergens:** Confirm whether allergens must be associated with individual ingredients rather than only the complete dish.

3. **Dish categories:** Confirm the final category names against FR-MENU-05.

4. **Timestamp mapping:** The Python model and database use `updated_at`, while the API contract specifies `updatedAt`. The API mapping is implemented and verified in S2-FM-09.

5. **Identifier mapping:** Confirm how application-level `id` fields map to MongoDB document identifiers.

## 7. Pending Decisions

The following Atlas decisions are proposed by Faiza and pending Khansa's review for the S1-KF-01 decision log:

| Decision | Proposal | Status |
|---|---|---|
| IP access | Retain specific development IPs and the two approved Render outbound ranges; avoid unrestricted access. | Render ranges approved by Khansa on 26 November 2026; broader policy pending decision log |
| Sample data | Remove unused sample datasets only after inspection. | Completed for `sample_mflix`; no `sample_*` databases currently present |
| Backups | M0 backups are Off; restore testing is assigned to S4-FM-21 (Faiza). | Pending decision log |

**Approval:** Pending Khansa's review.