"""Bootstrap de api-gateway — punto de entrada del sistema."""

from fastapi import FastAPI

app = FastAPI(title="api-gateway", version="1.0.0")


@app.get("/health")
def health() -> dict[str, str]:
    """Endpoint de salud del punto de entrada."""
    return {"status": "ok", "service": "api-gateway"}
