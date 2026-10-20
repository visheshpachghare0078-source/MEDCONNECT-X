# Admin Dashboard

This directory contains the React dashboard for administrative workflows. It uses the
backend API and does not connect directly to the database.

## Structure

- `src/components/`: reusable interface components
- `src/pages/`: dashboard views and routes
- `src/services/`: API and platform integrations
- `src/models/`: dashboard data contracts
- `src/utils/`: small shared utilities
- `public/`: static assets

The current dashboard supports administrator sign-in with a six-digit
authenticator code, email-based password recovery, and doctor verification review.
Provision an administrator with the backend CLI and enroll its one-time TOTP
secret before signing in. Start the backend,
then run `npm install` and `npm run dev`. The default API address is
`http://localhost:8000/api/v1`; set `VITE_API_BASE_URL` to change it. The admin token is
kept in memory and cleared when you sign out or close the page. Sign-out calls the
backend logout endpoint to revoke that token; local sign-out still completes if the
API is unavailable, in which case the token remains valid only until it expires.
Password recovery uses the backend's short-lived emailed code and requires SMTP
delivery to be configured there.
If an administrator loses their authenticator, an operator can replace the seed
with `python -m app.cli rotate-admin-mfa --email admin@example.com` and deliver
the newly printed enrollment secret through a secure channel.

The dashboard also provides a read-only audit activity feed with actor, action,
resource, and time-range filters. It loads older events through the backend's
cursor parameters and displays only audit metadata, not clinical content or
request payloads.
