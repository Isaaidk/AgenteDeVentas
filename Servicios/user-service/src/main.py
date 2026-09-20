"""HTTP API de identidad de negocio, roles y autorizacion del edge."""

import logging
from typing import Annotated
from uuid import UUID

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from src.application import RoleService, UserService
from src.database import get_session
from src.domain import InactiveUserError
from src.infrastructure import SqlAlchemyRoleRepository, SqlAlchemyUserRepository
from src.schemas import (
    AuthorizationRead,
    RoleAssignment,
    RoleCreate,
    RoleList,
    RoleRead,
    RoleUpdate,
    UserCreate,
    UserList,
    UserRead,
    UserUpdate,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="user-service", version="1.0.0")


@app.exception_handler(Exception)
async def unhandled_exception(request: Request, error: Exception) -> JSONResponse:
    logger.exception("Unhandled error processing %s", request.url.path, exc_info=error)
    return JSONResponse(status_code=500, content={"detail": "internal server error"})


async def tenant_context(x_tenant_id: Annotated[str | None, Header()] = None) -> UUID:
    """Resuelve el tenant desde el header inyectado por el edge.

    El `tenant_id` nunca se acepta desde el cuerpo de la peticion (ADR-003).
    """
    if not x_tenant_id:
        raise HTTPException(status_code=400, detail="missing X-Tenant-Id header")
    try:
        return UUID(x_tenant_id)
    except ValueError as error:
        raise HTTPException(
            status_code=400, detail="X-Tenant-Id must be a UUID"
        ) from error


def get_user_service(session: AsyncSession = Depends(get_session)) -> UserService:
    return UserService(
        SqlAlchemyUserRepository(session), SqlAlchemyRoleRepository(session)
    )


def get_role_service(session: AsyncSession = Depends(get_session)) -> RoleService:
    return RoleService(SqlAlchemyRoleRepository(session))


TenantId = Annotated[UUID, Depends(tenant_context)]
UserServiceDep = Annotated[UserService, Depends(get_user_service)]
RoleServiceDep = Annotated[RoleService, Depends(get_role_service)]


@app.get("/health")
def health() -> dict[str, str]:
    """Endpoint de salud para comprobar que el servicio esta vivo."""
    return {"status": "ok", "service": "user-service"}


@app.get("/internal/authorization", response_model=AuthorizationRead)
async def authorization(
    service: UserServiceDep,
    x_auth_user_id: Annotated[str | None, Header()] = None,
) -> AuthorizationRead:
    """Contexto de autorizacion del edge. Contrato congelado en ADR-004.

    No valida tokens ni consulta otros servicios: es autoridad sobre el vinculo
    `auth_user_id -> (tenant, roles, permisos)`.
    """
    if not x_auth_user_id:
        raise HTTPException(status_code=422, detail="missing X-Auth-User-Id header")
    try:
        auth_user_id = UUID(x_auth_user_id)
    except ValueError as error:
        raise HTTPException(
            status_code=422, detail="X-Auth-User-Id must be a UUID"
        ) from error
    try:
        return AuthorizationRead.model_validate(
            await service.resolve_authorization(auth_user_id)
        )
    except InactiveUserError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@app.post("/api/v1/users", response_model=UserRead, status_code=201)
async def create_user(
    payload: UserCreate,
    tenant_id: TenantId,
    service: UserServiceDep,
) -> UserRead:
    try:
        return UserRead.model_validate(await service.create(tenant_id, payload))
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@app.get("/api/v1/users", response_model=UserList)
async def list_users(
    tenant_id: TenantId,
    service: UserServiceDep,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> UserList:
    users, total = await service.list(tenant_id, limit=limit, offset=offset)
    return UserList(
        items=[UserRead.model_validate(user) for user in users],
        total=total,
        limit=limit,
        offset=offset,
    )


@app.get("/api/v1/users/{user_id}", response_model=UserRead)
async def get_user(
    user_id: UUID,
    tenant_id: TenantId,
    service: UserServiceDep,
) -> UserRead:
    try:
        return UserRead.model_validate(await service.get(tenant_id, user_id))
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@app.patch("/api/v1/users/{user_id}", response_model=UserRead)
async def update_user(
    user_id: UUID,
    payload: UserUpdate,
    tenant_id: TenantId,
    service: UserServiceDep,
) -> UserRead:
    try:
        return UserRead.model_validate(
            await service.update(tenant_id, user_id, payload)
        )
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@app.delete("/api/v1/users/{user_id}", response_model=UserRead)
async def deactivate_user(
    user_id: UUID,
    tenant_id: TenantId,
    service: UserServiceDep,
) -> UserRead:
    """Soft delete: pasa el usuario a `inactive` sin borrarlo."""
    try:
        return UserRead.model_validate(await service.deactivate(tenant_id, user_id))
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@app.post("/api/v1/users/{user_id}/roles", response_model=RoleRead, status_code=201)
async def assign_role(
    user_id: UUID,
    payload: RoleAssignment,
    tenant_id: TenantId,
    service: UserServiceDep,
) -> RoleRead:
    try:
        return RoleRead.model_validate(
            await service.assign_role(tenant_id, user_id, payload.role_id)
        )
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@app.delete("/api/v1/users/{user_id}/roles/{role_id}", status_code=204)
async def remove_role(
    user_id: UUID,
    role_id: UUID,
    tenant_id: TenantId,
    service: UserServiceDep,
) -> None:
    try:
        await service.remove_role(tenant_id, user_id, role_id)
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@app.post("/api/v1/roles", response_model=RoleRead, status_code=201)
async def create_role(
    payload: RoleCreate,
    tenant_id: TenantId,
    service: RoleServiceDep,
) -> RoleRead:
    try:
        return RoleRead.model_validate(await service.create(tenant_id, payload))
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@app.get("/api/v1/roles", response_model=RoleList)
async def list_roles(
    tenant_id: TenantId,
    service: RoleServiceDep,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> RoleList:
    roles, total = await service.list(tenant_id, limit=limit, offset=offset)
    return RoleList(
        items=[RoleRead.model_validate(role) for role in roles],
        total=total,
        limit=limit,
        offset=offset,
    )


@app.patch("/api/v1/roles/{role_id}", response_model=RoleRead)
async def update_role(
    role_id: UUID,
    payload: RoleUpdate,
    tenant_id: TenantId,
    service: RoleServiceDep,
) -> RoleRead:
    try:
        return RoleRead.model_validate(
            await service.update(tenant_id, role_id, payload)
        )
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
