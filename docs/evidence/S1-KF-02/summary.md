# S1-KF-02 LLM latency test: run 2 results

**Task:** S1-KF-02 (feeds Phase 0 verdict 3 and decision-log row 8)
**Owner:** Khansa Farooq
**Raw data:** `results_run_2.csv` (30 calls, columns: id, language, prompt, latency_s, ttft_s, status, error, tokens_out, reply)
**Budget:** ARIA must answer in under 3 s or the rule-based fallback shows (SRS 2.5, FR-FBK)

| Set | Calls | OK | Median (s) | p95 (s) | Slowest (s) | Over 3 s |
|---|---|---|---|---|---|---|
| All | 30 | 30 | 0.573 | 0.842 | 2.346 | 0 |
| English | 20 | 20 | 0.566 | 0.669 | 0.860 | 0 |
| Urdu | 10 | 10 | 0.607 | 1.659 | 2.346 | 0 |

p95 uses linear interpolation between the two nearest ranked values. Latency is the full-reply time (`ttft_s` was not recorded). The slowest call is #29, an Urdu prompt.

**Verdict: PASS, with conditions**

Conditions:
1. 30 calls is a small sample and Urdu has only 10, so the Urdu p95 is not reliable. Repeat with 50 or more calls, at least 20 in Urdu, before Week 14.
2. Latency was measured by the test script, not from a phone over mobile data. The 3 s budget includes the network, so the Week 14 slow-LLM demo must measure end to end.
3. Free-tier rate limits were not tested. Test 5 simultaneous users (NFR-PERF-08) in Week 16.
4. The 3 s timeout and the rule-based fallback stay required whatever the result.

Model id used: FILL IN (not recorded in the CSV).
Run date: FILL IN.
