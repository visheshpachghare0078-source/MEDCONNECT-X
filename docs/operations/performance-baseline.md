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

No baseline has been run yet. Before treating results as evidence, record
latency percentiles, error rate, response sizes, resource limits, database
utilization, and any throttling observed; repeat after material infrastructure
or schema changes.
