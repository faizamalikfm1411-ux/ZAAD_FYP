# Decision: no Redis cache (S2-KF-11)
Date: 22 Nov 2026 | Owner: Khansa Farooq | Reviewer: Faiza Malik | Status: proposed, log in decision-log.md by 30 Nov

**Decision.** ZAAD adopts no Redis or other server-side cache for the MVP. A cache is added only when a measured benefit is shown.

**Why.**
- The safety path must always read current data. The Guardian never serves SAFE from stale data (SRS 2.7.2); a cache adds a staleness risk to the one place it must not exist.
- Load is small: one restaurant, a 20-dish menu, a demo audience. `/menu` is one small document served by FastAPI from MongoDB.
- The app already caches the right things on the client: the service worker keeps the app shell and thumbnails, and the TypeScript Guardian runs locally on cached dish data (plan 6.4).
- Redis adds a service to host, secure and monitor, and costs money against a 30,000 PKR project budget.
- SRS adopts a cache only with measured benefit (plan, Section 8).

**When we would revisit.** `/menu` or `/allergy/check` p95 above 500 ms on staging under 20 concurrent users, or free-tier database limits hit. Then measure, record the numbers here, and decide.

**Consequence.** `updatedAt` on each dish is the only freshness signal; the Guardian treats dishes older than the configured limit as stale (assumption: 30 days, register #26).
