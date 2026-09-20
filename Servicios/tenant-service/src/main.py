"""HTTP API del servicio multi-tenant."""

import logging
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from src.application import TenantService
from src.database import get_session
from src.infrastructure import SqlAlchemyTenantRepository
from src.schemas import TenantCreate, TenantList, TenantRead, TenantUpdate

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="tenant-service", version="1.0.0")


@app.exception_handler(Exception)
async def unhandled_exception(request: Request, error: Exception) -> JSONResponse:
    logger.exception("Unhandled error processing %s", request.url.path, exc_info=error)
    return JSONResponse(status_code=500, content={"detail": "internal server error"})


def get_tenant_service(
    session: AsyncSession = Depends(get_session),
) -> TenantService:
    return TenantService(SqlAlchemyTenantRepository(session))


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "tenant-service"}


@app.post("/api/v1/tenants", response_model=TenantRead, status_code=201)
async def create_tenant(
    payload: TenantCreate,
    service: TenantService = Depends(get_tenant_service),
) -> TenantRead:
    try:
        return TenantRead.model_validate(await service.create(payload))
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@app.get("/api/v1/tenants/{tenant_id}", response_model=TenantRead)
async def get_tenant(
    tenant_id: UUID,
    service: TenantService = Depends(get_tenant_service),
) -> TenantRead:
    try:
        return TenantRead.model_validate(await service.get_by_id(tenant_id))
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@app.get("/api/v1/tenants", response_model=TenantList)
async def list_tenants(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    service: TenantService = Depends(get_tenant_service),
) -> TenantList:
    tenants, total = await service.list(limit=limit, offset=offset)
    return TenantList(
        items=[TenantRead.model_validate(tenant) for tenant in tenants],
        total=total,
        limit=limit,
        offset=offset,
    )


@app.patch("/api/v1/tenants/{tenant_id}", response_model=TenantRead)
async def update_tenant(
    tenant_id: UUID,
    payload: TenantUpdate,
    service: TenantService = Depends(get_tenant_service),
) -> TenantRead:
    try:
        return TenantRead.model_validate(
            await service.update(tenant_id, payload)
        )
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@app.delete("/api/v1/tenants/{tenant_id}", response_model=TenantRead)
async def deactivate_tenant(
    tenant_id: UUID,
    service: TenantService = Depends(get_tenant_service),
) -> TenantRead:
    try:
        return TenantRead.model_validate(await service.deactivate(tenant_id))
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
