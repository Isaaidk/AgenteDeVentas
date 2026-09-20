from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.domain import Tenant, TenantStatus
from src.models import TenantModel


def to_domain(model: TenantModel) -> Tenant:
    return Tenant(
        id=model.id,
        name=model.name,
        slug=model.slug,
        country=model.country,
        timezone=model.timezone,
        language=model.language,
        status=TenantStatus(model.status),
        created_at=model.created_at,
        updated_at=model.updated_at,
    )


class SqlAlchemyTenantRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, tenant: Tenant) -> Tenant:
        model = TenantModel(
            id=tenant.id,
            name=tenant.name,
            slug=tenant.slug,
            country=tenant.country,
            timezone=tenant.timezone,
            language=tenant.language,
            status=tenant.status,
            created_at=tenant.created_at,
            updated_at=tenant.updated_at,
        )
        self.session.add(model)
        try:
            await self.session.commit()
            await self.session.refresh(model)
        except IntegrityError as error:
            await self.session.rollback()
            raise ValueError("tenant slug already exists") from error
        return to_domain(model)

    async def get_by_id(self, tenant_id: UUID) -> Tenant | None:
        result = await self.session.execute(
            select(TenantModel).where(TenantModel.id == tenant_id)
        )
        model = result.scalar_one_or_none()
        return to_domain(model) if model else None

    async def get_by_slug(self, slug: str) -> Tenant | None:
        result = await self.session.execute(
            select(TenantModel).where(TenantModel.slug == slug)
        )
        model = result.scalar_one_or_none()
        return to_domain(model) if model else None

    async def list(self, limit: int, offset: int) -> tuple[list[Tenant], int]:
        rows = await self.session.execute(
            select(TenantModel)
            .order_by(TenantModel.created_at, TenantModel.id)
            .limit(limit)
            .offset(offset)
        )
        count = await self.session.scalar(
            select(func.count()).select_from(TenantModel)
        )
        return [to_domain(model) for model in rows.scalars()], int(count or 0)

    async def update(self, tenant: Tenant) -> Tenant:
        model = await self.session.get(TenantModel, tenant.id)
        if model is None:
            raise LookupError("tenant not found")
        model.name = tenant.name
        model.slug = tenant.slug
        model.country = tenant.country
        model.timezone = tenant.timezone
        model.language = tenant.language
        model.status = tenant.status
        model.updated_at = tenant.updated_at
        try:
            await self.session.commit()
            await self.session.refresh(model)
        except IntegrityError as error:
            await self.session.rollback()
            raise ValueError("tenant slug already exists") from error
        return to_domain(model)