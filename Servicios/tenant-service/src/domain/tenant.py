from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Protocol
from uuid import UUID


class TenantStatus(StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"


@dataclass(slots=True)
class Tenant:
    id: UUID
    name: str
    slug: str
    country: str
    timezone: str
    language: str
    status: TenantStatus
    created_at: datetime
    updated_at: datetime


class TenantRepository(Protocol):
    async def create(self, tenant: Tenant) -> Tenant: ...

    async def get_by_id(self, tenant_id: UUID) -> Tenant | None: ...

    async def get_by_slug(self, slug: str) -> Tenant | None: ...

    async def list(self, limit: int, offset: int) -> tuple[list[Tenant], int]: ...

    async def update(self, tenant: Tenant) -> Tenant: ...