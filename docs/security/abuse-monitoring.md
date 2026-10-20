# Abuse monitoring and ingress controls

## API threshold events

The database-backed rate limiter emits one structured warning when an identity
first exceeds a scope's configured limit in a fixed time window. The event name
is `security.rate_limit.threshold_exceeded`. Its JSON fields include the scope,
threshold, window length, retry delay, and an HMAC identity hash scoped to that
window. The event does not include a raw IP address, account email, request body,
query string, or authorization token. Repeated requests in the same scope/window
remain limited without generating a log line for every attempt.

Forward application stdout to the deployment's access-controlled log service.
Alert on the threshold event, grouping by scope and monitoring repeated windows;
set the alert threshold and retention in the hosting platform. Also alert on
sustained API `429` and `503` counts. This repository emits the signal but does
not configure a hosted log destination or page an operator.

## Nginx edge example

[`deploy/nginx/medconnect-api.conf.example`](../../deploy/nginx/medconnect-api.conf.example)
provides an Nginx configuration for a host-based deployment. It applies shared
per-IP request and connection limits, tighter limits on login, registration, and
password-reset endpoints, a 1 MiB general body cap, request timeouts, HTTPS, and
privacy-minimized access logs. The medical-record subpath allows up to 21 MiB
for multipart framing around a 20 MiB attachment. Replace its hostname and
certificate paths before use. Adjust per-IP limits for expected shared clinic
and household networks.

The example assumes Nginx is the direct public entry point and proxies to the
API port on the same host. Set `API_BIND_ADDRESS=127.0.0.1` so Compose does not
publish the API directly on public interfaces. Set `TRUSTED_PROXY_IPS` to the
actual address or narrow CIDR of the Docker-side proxy peer observed by the API;
never trust client-supplied forwarded headers or a broad network by default. If a
trusted load balancer sits in front of Nginx, configure Nginx's real-IP handling
with only that provider's published proxy ranges before forwarding the address.

The API counters and Nginx limits reduce repeated application requests and
bound request resource use. They do not absorb network-saturating attacks. Use a
provider WAF or DDoS service for volumetric traffic and configure the hosting
platform to retain logs and deliver alerts. No staging ingress or hosted alert
rule has been deployed or verified in this repository.
