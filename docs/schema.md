# ZAAD Database Schema Draft

**Task:** S1-FM-02  
**Status:** Draft - Pending Review  
**Prepared by:** Faiza  
**Last updated:** 2026-11-22

## 1. Overview

ZAAD uses MongoDB Atlas as its database. The initial schema draft defines three proposed application collections:

- `users`
- `profiles`
- `dishes`

These collections are based on the current backend Pydantic models in `backend/app/schemas.py`. They are proposed application collections and have not yet been created in MongoDB Atlas. MongoDB will create the database and collections when the application performs its first write.

Field definitions remain subject to review and approval.

## 2. Collection: users

Stores user account information.

| Field | Type | Description |
|---|---|---|
| id | string | Unique user identifier |
| email | string | User email address |
| password_hash | string | Hashed user password |
| created_at | datetime | Account creation timestamp |

**Planned indexes:**
- Unique index on `email` (to be created in S2-FM-07).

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

**Planned indexes:**
- Unique index on `user_id` (to be created in S2-FM-07).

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
| allergen_ids | array of strings | Allergen identifiers associated with the dish |
| trace_flags | array of strings | Possible cross-contamination indicators |
| nutrition | object | Nutritional information |
| nutrition.calories_kcal | float | Calories in kcal |
| nutrition.protein_g | float | Protein in grams |
| nutrition.carbs_g | float | Carbohydrates in grams |
| nutrition.fat_g | float | Fat in grams |
| nutrition.sugar_g | float | Sugar in grams |
| category | string | Dish category |
| thumbnail_url | string | Thumbnail image URL |
| poster_url | string | Poster image URL |
| glb_url | string | 3D model asset URL |
| updatedAt | datetime | Last dish update timestamp |

**Note:** The Python model and database use `updated_at`. The API contract specifies `updatedAt`. The serialization alias is planned for S2-FM-09 and has not yet been implemented or verified in the API layer.

## 5. MongoDB Atlas M0 Notes

**Cluster:** `zaad-cluster`  
**Provider:** AWS  
**Region:** Mumbai (`ap-south-1`)  
**Tier:** Free M0  
**MongoDB version:** 8.0.37  
**Backups:** Off  
**Database user:** `zaad_admin`

**Database permissions:** Verified on 18 November 2026. The `zaad_admin` user has the `readWrite` privilege on the `zaad` database, covering all collections (`*`). No built-in role is selected; the permission is assigned through Specific Privileges.

**Database state:** The Atlas cluster currently contains no databases, collections, or documents. The `zaad` database has not yet been created. This is expected at the schema-draft stage; database initialization and first writes are planned for later implementation tasks.

**Sample databases:** No `sample_*` databases are currently present in the cluster as of 18 November 2026. The `sample_mflix` database was reported removed. The current inspection confirms that no sample databases are present, but does not establish whether all sample databases were previously loaded or removed.

### Network Access

- Two specific IP addresses are currently allowed for development.
- No unrestricted `0.0.0.0/0` access rule is configured.
- Any additional deployment access must be reviewed and restricted appropriately.
- Network access configuration must be reviewed during deployment under S1-FM-04.

A third allowlist entry (`202.47.63.23/32`) was needed on 22 Nov 2026 because the development IP changed and `/health/db` failed until it was added. Dynamic IPs make a specific allowlist fragile for development and for the deployed API.

### Storage and Sample Data

- Initial observed storage usage at setup: 143.17 MB (historical).
- The `sample_mflix` sample database was reported removed after confirming it was not being used by the ZAAD team.
- Current logical size: 0.0 B, verified on 18 November 2026.
- The cluster currently contains no databases, collections, or documents.
- No `sample_*` databases are present as of 18 November 2026.

### Backup and Restore

- Atlas M0 backups are currently Off.
- Restore test ownership: S4-FM-21 (Faiza).

## 6. Open Questions

The following decisions require review before the schema is finalized:

1. **Nutrition fields:** Confirm the required nutritional metrics and their units.

2. **Ingredient-level allergens:** Confirm whether allergens must be associated with individual ingredients rather than only the complete dish.

3. **Dish categories:** Confirm the final category names against FR-MENU-05.

4. **Timestamp mapping:** The Python model and database use `updated_at`, while the API contract specifies `updatedAt`. The serialization alias is planned for S2-FM-09 and has not yet been implemented or verified.

5. **Identifier mapping:** Confirm how application-level `id` fields map to MongoDB document identifiers.

## 7. Pending Decisions

The following Atlas decisions are proposed by Faiza and pending Khansa's review for the S1-KF-01 decision log:

| Decision | Proposal | Status |
|---|---|---|
| IP access | Keep specific development IPs; avoid unrestricted access unless deployment requires it. | Pending Khansa |
| Sample data | Remove unused sample datasets only after inspection. | Completed for `sample_mflix`; no `sample_*` databases currently present |
| Backups | M0 backups are Off; restore testing is assigned to S4-FM-21 (Faiza). | Pending decision log |

**Approval:** Pending Khansa's review.