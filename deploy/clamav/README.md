# Managed ClamAV Sidecar Service

Deploy this container as a private internal service (for example on Render Private Services, Railway Private Networking, or ECS/Kubernetes sidecar) so medical document and doctor verification uploads always have an always-on malware scanner without relying on local tunnels.

## Required Environment Variables
- `MEDICAL_DOCUMENT_SCANNER_TOKEN`: Shared bearer token checked by `clamav_http_gateway.py` and sent by the FastAPI backend.

## API Backend Configuration
Set on the FastAPI backend:
- `MEDICAL_DOCUMENT_SCAN_ENABLED=true`
- `MEDICAL_DOCUMENT_SCANNER_URL=http://<private-clamav-service>:8080`
- `MEDICAL_DOCUMENT_SCANNER_TOKEN=<same-shared-token>`
