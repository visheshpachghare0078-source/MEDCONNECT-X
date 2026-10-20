# Observability and alerting

## Signals in the application

- Request logs use a strict structured-field allowlist and contain the route
  template, method, status class, duration, and generated request ID. They do
  not include request bodies, query strings, authorization headers, or patient
  identifiers.
- Optional Sentry reporting is enabled by setting `SENTRY_DSN`. The integration
  disables default PII, local variables, breadcrumbs, request payloads, cookies,
  query strings, and user context before sending an event. Use a dedicated
  project with restricted access and a documented retention period.
- Prometheus aggregates are served at `/api/v1/metrics` when
  `METRICS_ENABLED=true`. Labels are limited to HTTP method, route template, and
  response status class. IDs and raw URLs are never labels. Metrics are disabled
  by default.

## Scrape and alerts

Expose `/api/v1/metrics` only on a private network path available to the
approved Prometheus scraper. Do not publish the scrape path through a public
ingress. Configure a Prometheus job named `medconnect-api` and load
`deploy/prometheus-alerts.yml`; it alerts on target loss, a sustained 5xx rate
above 5%, and p95 request latency above one second. Connect Alertmanager to an
operator-owned paging destination, set an on-call owner, and conduct a delivery
check before staging or production use. Those external routing decisions are
deployment evidence, not encoded secrets in this repository.

Example scrape configuration for a private network:

```yaml
scrape_configs:
  - job_name: medconnect-api
    metrics_path: /api/v1/metrics
    static_configs:
      - targets: ["medconnect-api.internal:8000"]
```

## Dependency monitoring

`.github/dependabot.yml` checks Python, npm, Dart/Flutter, and GitHub Actions
dependencies weekly and opens bounded update pull requests. Review update diffs
and run the repository CI before merging. Do not enable unattended dependency
merges for this service.

## Operator setup

1. Store `SENTRY_DSN` in the deployment secret manager; keep sampling at zero
   until an operator has reviewed the data flow and retention configuration.
2. Keep `METRICS_ENABLED=false` until private scrape connectivity and ingress
   restrictions are in place; then set it in the service environment.
3. Load the alert rules and connect Alertmanager to the staffed on-call route.
4. Trigger a controlled synthetic error and a temporary test alert in staging,
   verify the Sentry and paging paths, then remove the test event/rule.
5. Record owners, retention, alert delivery evidence, and unresolved findings in
   the deployment review before any real patient data is used.
