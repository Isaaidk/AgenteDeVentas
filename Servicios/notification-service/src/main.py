"""Bootstrap de notification-service — servicio FastAPI mínimo."""

from fastapi import FastAPI

app = FastAPI(title="notification-service", version="1.0.0")


@app.get("/health")
def health() -> dict[str, str]:
    """Endpoint de salud para comprobar que el servicio está vivo."""
    return {"status": "ok", "service": "notification-service"}
