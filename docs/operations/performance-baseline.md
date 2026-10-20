# API performance baseline

`backend/performance/k6_api_baseline.js` is a repeatable starter load profile
for the health and doctor-directory routes. It ramps from 10 to 25 virtual users
over five minutes and applies initial thresholds of fewer than 1% failed HTTP
requests and a 95th percentile below one second. These are pilot investigation
thresholds, not a production capacity or service-level commitment.

Run it only against a disposable local or explicitly approved staging
environment, with synthetic accounts and data:

```sh
API_BASE_URL=http://127.0.0.1:8000/api/v1 k6 run backend/performance/k6_api_baseline.js
```

The script refuses non-loopback URLs by default. For an approved staging run,
set `ALLOW_NON_LOOPBACK=1` and pass the exact staging API URL. Set
`ACCESS_TOKEN` to a short-lived synthetic-user token if authenticated directory
behavior is being evaluated. Never use real patient data or production tokens.
Store the k6 summary with the tested commit, API/database versions, environment
size, and configuration. Do not include bearer tokens in reports.

## Local baseline record

**Date:** 2026-10-21  
**Environment:** isolated local FastAPI process, disposable PostgreSQL 16
container, loopback only, ApacheBench 2.3, synthetic accounts and provider data.  
**Dataset:** 250 synthetic verified doctors; no real patient data.

| Route / check | Load | Result |
| --- | --- | --- |
| `/health` | 1,200 requests, concurrency 25 | 0 non-200 responses; p95 7 ms, maximum 12 ms. |
| `/ready` | 1,200 requests, concurrency 25 | 0 non-200 responses; p95 22 ms, maximum 56 ms. |
| Authenticated `/doctors?query=Synthetic%20Provider&limit=25` | 80 requests, concurrency 4, 250 directory rows | 80 HTTP 200; 0 failed requests; p95 57 ms, p99 68 ms; 125 requests/second. The response returned 25 ranked entries. |
| Directory rate limit | 91 requests, concurrency 10, second synthetic user | 90 HTTP 200 and one expected HTTP 429 at the configured 90-request window limit. |

This is a short local burst baseline, not the five-minute k6 ramp and not a
production capacity claim. The API ran as one local worker and the measurements
do not cover real provider infrastructure, multiple workers, external services,
large medical documents, or production-sized data. Re-run the documented k6
profile against an approved staging environment before setting release capacity
or recovery targets.
