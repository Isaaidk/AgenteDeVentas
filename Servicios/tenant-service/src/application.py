from datetime import datetime, timezone
from uuid import UUID, uuid4

from src.domain import Tenant, TenantRepository, TenantStatus
from src.schemas import TenantCreate, TenantUpdate


class TenantService:
    def __init__(self, repository: TenantRepository) -> None:
        self.repository = repository

    async def create(self, payload: TenantCreate) -> Tenant:
        if await self.repository.get_by_slug(payload.slug):
            raise ValueError("tenant slug already exists")
        now = datetime.now(timezone.utc)
        tenant = Tenant(
            id=uuid4(),
            name=payload.name,
            slug=payload.slug,
            country=payload.country,
            timezone=payload.timezone,
            language=payload.language,
            status=TenantStatus.ACTIVE,
            created_at=now,
            updated_at=now,
        )
        try:
            return await self.repository.create(tenant)
        except ValueError:
            raise

    async def get_by_id(self, tenant_id: UUID) -> Tenant:
        tenant = await self.repository.get_by_id(tenant_id)
        if tenant is None:
            raise LookupError("tenant not found")
        return tenant

    async def get_by_slug(self, slug: str) -> Tenant:
        tenant = await self.repository.get_by_slug(slug)
        if tenant is None:
            raise LookupError("tenant not found")
        return tenant

    async def list(self, limit: int = 50, offset: int = 0) -> tuple[list[Tenant], int]:
        return await self.repository.list(limit=limit, offset=offset)

    async def update(self, tenant_id: UUID, payload: TenantUpdate) -> Tenant:
        tenant = await self.get_by_id(tenant_id)
        changes = payload.model_dump(exclude_unset=True)
        new_slug = changes.get("slug")
        if new_slug and new_slug != tenant.slug:
            existing = await self.repository.get_by_slug(new_slug)
            if existing and existing.id != tenant.id:
                raise ValueError("tenant slug already exists")
        for field, value in changes.items():
            setattr(tenant, field, value)
        tenant.updated_at = datetime.now(timezone.utc)
        return await self.repository.update(tenant)

    async def deactivate(self, tenant_id: UUID) -> Tenant:
        tenant = await self.get_by_id(tenant_id)
        tenant.status = TenantStatus.INACTIVE
        tenant.updated_at = datetime.now(timezone.utc)
        return await self.repository.update(tenant)