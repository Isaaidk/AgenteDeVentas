"""Authentication and authorization API."""

import logging
from uuid import UUID

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from src.database import get_session
from src.schemas import LoginRequest, RefreshRequest, RegisterRequest, TokenResponse
from src.security import InvalidTokenError, decode_access_token
from src.service import AuthService

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="auth-service", version="1.0.0")


@app.exception_handler(Exception)
async def unhandled_error(request: Request, error: Exception) -> JSONResponse:
    logger.exception("Unhandled error on %s", request.url.path, exc_info=error)
    return JSONResponse(status_code=500, content={"detail": "internal server error"})


def get_auth_service(session: AsyncSession = Depends(get_session)) -> AuthService:
    return AuthService(session)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "auth-service"}


@app.get("/internal/authorize")
async def authorize(
    response: Response,
    authorization: str | None = Header(default=None),
) -> dict[str, str]:
    """Valida el token de acceso para el api-gateway.

    Pensado para el `auth_request` de Nginx: responde 200 e inyecta `X-User-Id`
    cuando el token es valido, o 401 en caso contrario. No consulta otros
    servicios: auth-service es autonomo.
    """
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="missing bearer token")
    token = authorization.split(" ", 1)[1].strip()
    try:
        user_id = decode_access_token(token)
    except InvalidTokenError as error:
        raise HTTPException(status_code=401, detail=str(error)) from error
    response.headers["X-User-Id"] = str(user_id)
    return {"user_id": str(user_id)}


@app.post("/api/v1/auth/register", response_model=TokenResponse, status_code=201)
async def register(
    payload: RegisterRequest,
    service: AuthService = Depends(get_auth_service),
) -> TokenResponse:
    try:
        return await service.register(payload)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@app.post("/api/v1/auth/login", response_model=TokenResponse)
async def login(
    payload: LoginRequest,
    service: AuthService = Depends(get_auth_service),
) -> TokenResponse:
    try:
        return await service.login(payload)
    except LookupError as error:
        raise HTTPException(status_code=401, detail="invalid credentials") from error


@app.post("/api/v1/auth/refresh", response_model=TokenResponse)
async def refresh(
    payload: RefreshRequest,
    service: AuthService = Depends(get_auth_service),
) -> TokenResponse:
    try:
        return await service.refresh(payload.refresh_token)
    except LookupError as error:
        raise HTTPException(status_code=401, detail="invalid refresh token") from error


@app.post("/api/v1/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    payload: RefreshRequest,
    service: AuthService = Depends(get_auth_service),
) -> None:
    await service.logout(payload.refresh_token)
