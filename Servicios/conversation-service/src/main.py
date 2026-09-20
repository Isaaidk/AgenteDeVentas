"""Bootstrap de conversation-service — servicio FastAPI mínimo."""

from fastapi import FastAPI

app = FastAPI(title="conversation-service", version="1.0.0")


@app.get("/health")
def health() -> dict[str, str]:
    """Endpoint de salud para comprobar que el servicio está vivo."""
    return {"status": "ok", "service": "conversation-service"}
