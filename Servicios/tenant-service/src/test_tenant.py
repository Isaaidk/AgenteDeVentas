from collections.abc import AsyncIterator
from uuid import uuid4

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from src.database import get_session
from src.infrastructure import SqlAlchemyTenantRepository
from src.main import app
from src.models import Base
from src.application import TenantService
from src.schemas import TenantCreate, TenantUpdate


@pytest_asyncio.fixture
async def session() -> AsyncIterator[AsyncSession]:
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as value:
        yield value
    await engine.dispose()


def payload(slug: str = "acme") -> TenantCreate:
    return TenantCreate(
        name="Acme Corp",
        slug=slug,
        country="EC",
        timezone="America/Guayaquil",
        language="es",
    )


@pytest.mark.asyncio
async def test_create_get_by_id_and_slug(session: AsyncSession) -> None:
    service = TenantService(SqlAlchemyTenantRepository(session))
    created = await service.create(payload())

    assert (await service.get_by_id(created.id)).slug == "acme"
    assert (await service.get_by_slug("acme")).id == created.id


@pytest.mark.asyncio
async def test_list_and_update_tenants(session: AsyncSession) -> None:
    service = TenantService(SqlAlchemyTenantRepository(session))
    await service.create(payload("acme"))
    await service.create(payload("globex"))

    tenants, total = await service.list(limit=1, offset=0)
    updated = await service.update(
        tenants[0].id, TenantUpdate(name="Updated Acme", slug="updated-acme")
    )

    assert total == 2
    assert updated.name == "Updated Acme"
    assert updated.slug == "updated-acme"


@pytest.mark.asyncio
async def test_duplicate_slug_raises_conflict_error(session: AsyncSession) -> None:
    service = TenantService(SqlAlchemyTenantRepository(session))
    await service.create(payload())

    with pytest.raises(ValueError, match="slug already exists"):
        await service.create(payload())


@pytest.mark.asyncio
async def test_missing_tenant_raises_not_found_error(session: AsyncSession) -> None:
    service = TenantService(SqlAlchemyTenantRepository(session))

    with pytest.raises(LookupError, match="tenant not found"):
        await service.get_by_id(uuid4())


@pytest.mark.asyncio
async def test_deactivate_is_soft_delete(session: AsyncSession) -> None:
    service = TenantService(SqlAlchemyTenantRepository(session))
    created = await service.create(payload())

    deactivated = await service.deactivate(created.id)
    persisted = await service.get_by_id(created.id)

    assert deactivated.status.value == "inactive"
    assert persisted.status.value == "inactive"


@pytest.mark.asyncio
async def test_http_duplicate_and_missing_errors(session: AsyncSession) -> None:
    async def override_session() -> AsyncIterator[AsyncSession]:
        yield session

    app.dependency_overrides[get_session] = override_session
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post("/api/v1/tenants", json=payload().model_dump())
            duplicate = await client.post(
                "/api/v1/tenants", json=payload().model_dump()
            )
            missing = await client.get(f"/api/v1/tenants/{uuid4()}")

        assert response.status_code == 201
        assert duplicate.status_code == 409
        assert missing.status_code == 404
    finally:
        app.dependency_overrides.clear()