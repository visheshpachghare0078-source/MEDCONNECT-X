# Temporary Mac ClamAV bridge for staging tests

This is a temporary, free path for **synthetic test files only**. It uses a
Cloudflare Quick Tunnel, which is public while running, and sends file bytes
through Cloudflare's network. Do not use it for real patient documents or as a
production scanning service. The gateway requires a long bearer token, limits
uploads to the configured document size, and never publishes ClamAV's TCP port.

## One-time setup

1. Deploy the backend version that supports `MEDICAL_DOCUMENT_SCANNER_URL` and
   `MEDICAL_DOCUMENT_SCANNER_TOKEN` before configuring these Render variables.
2. In the project root, create or edit the ignored `.env` file. Generate a
   unique token locally with `openssl rand -hex 32`; do not send it in chat or
   commit it. Put the same value in:

   ```dotenv
   MEDICAL_DOCUMENT_SCANNER_GATEWAY_TOKEN=<your-generated-random-value>
   ```

3. In Render's API environment settings, add `MEDICAL_DOCUMENT_SCANNER_TOKEN`
   with the same value using the dashboard's secret field. Keep
   `MEDICAL_DOCUMENT_SCAN_ENABLED=true`.

## Each time you want to test

1. Turn on the Mac, connect it to the internet, and keep it awake.
2. From the project root, start the private scanner and temporary tunnel:

   ```bash
   docker compose --profile remote-scanner up -d clamav-gateway cloudflared
   docker compose --profile remote-scanner logs -f cloudflared
   ```

3. Copy the generated `https://….trycloudflare.com` URL from the tunnel output.
   In Render, set `MEDICAL_DOCUMENT_SCANNER_URL` to that URL (without an extra
   path). Render restarts the API after the environment change.
4. Check the API readiness endpoint and confirm
   `medical_document_scanner_connected` is `true`. Upload only a harmless,
   synthetic test file.
5. When finished, stop the tunnel and gateway:

   ```bash
   docker compose --profile remote-scanner stop cloudflared clamav-gateway clamav
   ```

6. When you finish a test, stop the tunnel and scanner containers. Leave
   `MEDICAL_DOCUMENT_SCANNER_URL` and `MEDICAL_DOCUMENT_SCANNER_TOKEN` set in
   Render while `SUPABASE_SERVICE_ROLE_KEY` remains configured. The API requires
   a configured scanner at startup; with the Mac off, readiness will report the
   scanner unavailable and uploads fail closed, while the rest of the API can
   continue running. Do not remove those variables unless you are also disabling
   private document storage as part of a planned configuration change.

Quick Tunnel URLs change each time the tunnel starts, and Cloudflare describes
them as testing/development tunnels. Render environment changes and backend
restarts are manual for each test session. This is not a production deployment.
