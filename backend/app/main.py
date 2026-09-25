"""FastAPI application entry point."""

from fastapi import FastAPI


app = FastAPI(
	title="MEDCONNECT X API",
	version="0.1.0",
	description="Modular monolith API for secure doctor-patient communication.",
)


@app.get("/api/v1/health", tags=["system"])
def health_check() -> dict[str, str]:
	"""Return a minimal liveness response without requiring external services."""
	return {"status": "ok", "service": "medconnect-x-api"}
