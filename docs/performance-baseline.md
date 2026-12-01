# ZAAD API Performance Baseline

**Test date:** 1 December 2026
**Staging API:** https://zaad-api.onrender.com
**Deployed branch:** `deploy/staging`
**Deployed commit:** `10bc692`
**Service status:** Live

## 1. Test Setup

| Item | Configuration |
|---|---|
| Hosting | Render Free web service |
| Render region | Singapore |
| Database | MongoDB Atlas Free tier |
| Database region | Mumbai |
| Client connection | Ordinary home internet connection |
| Client location | Not recorded |
| Concurrent users | 5 |
| Rounds per user | 20 |
| Test account | Dedicated staging load-test account |
| Endpoints tested | `/health`, `/menu`, `/profile` |

Three load-test runs were performed. Each run used five concurrent users, with each user making 20 requests to each of the three endpoints.

This produced 100 requests per endpoint per run.

A warm-up request was sent before each run.

## 2. API Response-Time Results

The following table reports the median, p95, and maximum response times from the best and worst runs for each endpoint. Best and worst runs are selected using p95 response time.

All response times are in seconds.

| Endpoint | Best run | Median | p95 | Max | Worst run | Median | p95 | Max |
|---|---|---:|---:|---:|---|---:|---:|---:|
| `/health` | Run 3 | 0.138 | 0.229 | 0.359 | Run 2 | 0.149 | 0.264 | 0.395 |
| `/menu` | Run 2 | 0.228 | 0.328 | 0.398 | Run 1 | 0.227 | 0.584 | 0.782 |
| `/profile` | Run 1 | 0.223 | 0.334 | 0.702 | Run 3 | 0.219 | 0.390 | 0.489 |

All three runs completed with zero errors.

## 3. Concurrent Login Results

Each run measured five concurrent logins.

| Run | Login median | Login maximum |
|---|---:|---:|
| Run 1 | 3.203 s | 3.278 s |
| Run 2 | 2.620 s | 2.976 s |
| Run 3 | 2.725 s | 2.972 s |

Concurrent logins take longer than ordinary API reads because passwords are intentionally hashed using a computationally expensive process for security. This makes authentication more resource-intensive.

## 4. Cold-Start and Warm-Response Results

After 16 minutes without API requests, two consecutive health requests were measured.

| Measurement | Response time |
|---|---:|
| First request (cold start) | 28.646 s |
| Second request (warm response) | 0.357 s |

The first request experienced the delay associated with waking the Render Free service. The second request was served by the already-awake service.

## 5. Caveats and Limitations

- These measurements cover API response times only, not complete application workflows.
- The Render service uses free shared CPU resources.
- Testing was performed against one hosting and database region configuration.
- The load test used five concurrent users only.
- A dedicated test account was used.
- Results represent the tested staging environment and are not a guarantee of production performance.
- QR scanning, AR overlay rendering, 3D model loading, ARIA response time, and application launch time require separate end-to-end measurements using the real application.

## 6. Scope of Performance Evidence

This report provides an API-level performance baseline for the staging backend under five concurrent users.

The end-to-end performance targets in the SRS (QR under 1 second, overlay under 3 seconds, model under 2 seconds, ARIA under 3 seconds, and application launch under 3 seconds) are not measured or evaluated by this test. They will be measured separately when the real application is available.
