"""Tests async de identidad de negocio con SQLite aislado.

Cubren camino feliz, bordes, **cruce entre tenants** y el contrato interno
`/internal/authorization` congelado en ADR-004.
"""

from collections.abc import AsyncIterator
from uuid import UUID, uuid4

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import Column, Table, Uuid
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from src.application import RoleService, UserService
from src.database import get_session
from src.domain import InactiveUserError, UserStatus
from src.infrastructure import SqlAlchemyRoleRepository, SqlAlchemyUserRepository
from src.main import app
from src.models import Base, PermissionModel, RolePermissionModel
from src.schemas import RoleCreate, UserCreate, UserUpdate

TENANT_A = uuid4()
TENANT_B = uuid4()


@pytest_asyncio.fixture
async def session() -> AsyncIterator[AsyncSession]:
    # `users.tenant_id` referencia `tenants.id`, tabla de otro servicio
    # (ADR-002: la FK cruza servicios). Se declara una tabla minima para que
    # `create_all` resuelva la referencia. No hacen falta filas de tenant:
    # SQLite no aplica las claves foraneas por defecto.
    if "tenants" not in Base.metadata.tables:
        Table("tenants", Base.metadata, Column("id", Uuid, primary_key=True))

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


def user_payload(
    email: str = "ana@acme.com", auth_user_id: UUID | None = None
) -> UserCreate:
    return UserCreate(
        auth_user_id=auth_user_id or uuid4(), name="Ana", email=email
    )


def user_service(session: AsyncSession) -> UserService:
    return UserService(
        SqlAlchemyUserRepository(session), SqlAlchemyRoleRepository(session)
    )


def role_service(session: AsyncSession) -> RoleService:
    return RoleService(SqlAlchemyRoleRepository(session))


async def give_permission(session: AsyncSession, code: str) -> UUID:
    """El catalogo de permisos es global y no tiene API en F1 (ADR-004).

    `permissions.code` es unico a nivel de plataforma: cada codigo se inserta
    una sola vez y se enlaza a los roles que lo conceden.
    """
    permission = PermissionModel(id=uuid4(), code=code, description=None)
    session.add(permission)
    await session.commit()
    return permission.id


async def link_permission(
    session: AsyncSession, role_id: UUID, permission_id: UUID
) -> None:
    session.add(
        RolePermissionModel(
            id=uuid4(), role_id=role_id, permission_id=permission_id
        )
    )
    await session.commit()


# --- Usuarios -------------------------------------------------------------


@pytest.mark.asyncio
async def test_create_and_get_user(session: AsyncSession) -> None:
    service = user_service(session)
    created = await service.create(TENANT_A, user_payload())

    fetched = await service.get(TENANT_A, created.id)

    assert fetched.email == "ana@acme.com"
    assert fetched.status is UserStatus.ACTIVE
    assert created.tenant_id == TENANT_A


@pytest.mark.asyncio
async def test_list_users_is_tenant_scoped(session: AsyncSession) -> None:
    service = user_service(session)
    await service.create(TENANT_A, user_payload(email="a1@acme.com"))
    await service.create(TENANT_A, user_payload(email="a2@acme.com"))
    await service.create(TENANT_B, user_payload(email="b1@globex.com"))

    items_a, total_a = await service.list(TENANT_A)
    items_b, total_b = await service.list(TENANT_B)

    assert total_a == 2
    assert total_b == 1
    assert {user.email for user in items_a} == {"a1@acme.com", "a2@acme.com"}
    assert items_b[0].email == "b1@globex.com"


@pytest.mark.asyncio
async def test_user_of_another_tenant_is_not_found(session: AsyncSession) -> None:
    service = user_service(session)
    created = await service.create(TENANT_A, user_payload())

    with pytest.raises(LookupError, match="user not found"):
        await service.get(TENANT_B, created.id)

    with pytest.raises(LookupError, match="user not found"):
        await service.update(TENANT_B, created.id, UserUpdate(name="Intruso"))


@pytest.mark.asyncio
async def test_duplicate_email_in_same_tenant_conflicts(session: AsyncSession) -> None:
    service = user_service(session)
    await service.create(TENANT_A, user_payload(email="ana@acme.com"))

    with pytest.raises(ValueError, match="email already exists"):
        await service.create(TENANT_A, user_payload(email="ANA@acme.com"))


@pytest.mark.asyncio
async def test_auth_user_cannot_belong_to_two_tenants(session: AsyncSession) -> None:
    service = user_service(session)
    auth_user_id = uuid4()
    await service.create(TENANT_A, user_payload(auth_user_id=auth_user_id))

    with pytest.raises(ValueError, match="auth user already belongs"):
        await service.create(
            TENANT_B, user_payload(email="otra@globex.com", auth_user_id=auth_user_id)
        )


@pytest.mark.asyncio
async def test_deactivate_is_soft_delete(session: AsyncSession) -> None:
    service = user_service(session)
    created = await service.create(TENANT_A, user_payload())

    deactivated = await service.deactivate(TENANT_A, created.id)
    persisted = await service.get(TENANT_A, created.id)

    assert deactivated.status is UserStatus.INACTIVE
    assert persisted.status is UserStatus.INACTIVE
    assert persisted.email == "ana@acme.com"


# --- Roles y asignaciones -------------------------------------------------


@pytest.mark.asyncio
async def test_role_name_is_unique_per_tenant_only(session: AsyncSession) -> None:
    service = role_service(session)
    await service.create(TENANT_A, RoleCreate(name="admin"))
    other = await service.create(TENANT_B, RoleCreate(name="admin"))

    assert other.name == "admin"
    assert other.tenant_id == TENANT_B

    with pytest.raises(ValueError, match="role name already exists"):
        await service.create(TENANT_A, RoleCreate(name="ADMIN"))


@pytest.mark.asyncio
async def test_assign_and_remove_role(session: AsyncSession) -> None:
    users = user_service(session)
    roles = role_service(session)
    user = await users.create(TENANT_A, user_payload())
    role = await roles.create(TENANT_A, RoleCreate(name="agent"))

    assigned = await users.assign_role(TENANT_A, user.id, role.id)
    assert assigned.id == role.id

    with pytest.raises(ValueError, match="role already assigned"):
        await users.assign_role(TENANT_A, user.id, role.id)

    await users.remove_role(TENANT_A, user.id, role.id)

    with pytest.raises(LookupError, match="role assignment not found"):
        await users.remove_role(TENANT_A, user.id, role.id)


@pytest.mark.asyncio
async def test_assign_role_of_another_tenant_is_not_found(session: AsyncSession) -> None:
    users = user_service(session)
    roles = role_service(session)
    user_a = await users.create(TENANT_A, user_payload())
    role_b = await roles.create(TENANT_B, RoleCreate(name="admin"))

    with pytest.raises(LookupError, match="role not found"):
        await users.assign_role(TENANT_A, user_a.id, role_b.id)

    authorization = await users.resolve_authorization(user_a.auth_user_id)
    assert authorization.roles == []


# --- Contrato interno (ADR-004) ------------------------------------------


@pytest.mark.asyncio
async def test_resolve_authorization_sorts_and_dedupes(session: AsyncSession) -> None:
    users = user_service(session)
    roles = role_service(session)
    auth_user_id = uuid4()
    user = await users.create(TENANT_A, user_payload(auth_user_id=auth_user_id))
    manager = await roles.create(TENANT_A, RoleCreate(name="manager"))
    admin = await roles.create(TENANT_A, RoleCreate(name="admin"))
    read = await give_permission(session, "orders:read")
    write = await give_permission(session, "orders:write")
    # El mismo permiso global concedido por dos roles distintos no debe
    # duplicarse en la respuesta (ADR-004).
    await link_permission(session, manager.id, read)
    await link_permission(session, admin.id, read)
    await link_permission(session, admin.id, write)
    await users.assign_role(TENANT_A, user.id, manager.id)
    await users.assign_role(TENANT_A, user.id, admin.id)

    authorization = await users.resolve_authorization(auth_user_id)

    assert authorization.tenant_id == TENANT_A
    assert authorization.user_id == user.id
    assert authorization.roles == ["admin", "manager"]
    assert authorization.permissions == ["orders:read", "orders:write"]


@pytest.mark.asyncio
async def test_resolve_authorization_for_inactive_user(
    session: AsyncSession,
) -> None:
    users = user_service(session)
    auth_user_id = uuid4()
    user = await users.create(TENANT_A, user_payload(auth_user_id=auth_user_id))
    await users.deactivate(TENANT_A, user.id)

    with pytest.raises(InactiveUserError, match="not active"):
        await users.resolve_authorization(auth_user_id)


@pytest.mark.asyncio
async def test_resolve_authorization_for_unknown_auth_user(
    session: AsyncSession,
) -> None:
    users = user_service(session)

    with pytest.raises(LookupError, match="no business user"):
        await users.resolve_authorization(uuid4())


# --- HTTP -----------------------------------------------------------------


@pytest.mark.asyncio
async def test_http_requires_tenant_header(session: AsyncSession) -> None:
    async def override_session() -> AsyncIterator[AsyncSession]:
        yield session

    app.dependency_overrides[get_session] = override_session
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            body = user_payload().model_dump(mode="json")
            missing = await client.post("/api/v1/users", json=body)
            invalid = await client.post(
                "/api/v1/users", json=body, headers={"X-Tenant-Id": "not-a-uuid"}
            )
            health = await client.get("/health")

        assert missing.status_code == 400
        assert invalid.status_code == 400
        assert health.status_code == 200
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_http_isolation_and_internal_contract(session: AsyncSession) -> None:
    users = user_service(session)
    roles = role_service(session)
    auth_user_id = uuid4()
    user = await users.create(TENANT_A, user_payload(auth_user_id=auth_user_id))
    role = await roles.create(TENANT_A, RoleCreate(name="admin"))
    await users.assign_role(TENANT_A, user.id, role.id)

    headers_a = {"X-Tenant-Id": str(TENANT_A)}
    headers_b = {"X-Tenant-Id": str(TENANT_B)}

    async def override_session() -> AsyncIterator[AsyncSession]:
        yield session

    app.dependency_overrides[get_session] = override_session
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            body = user_payload(email="nuevo@acme.com").model_dump(mode="json")
            created = await client.post("/api/v1/users", json=body, headers=headers_a)
            duplicate = await client.post("/api/v1/users", json=body, headers=headers_a)
            # El mismo `auth_user_id` no puede existir en dos tenants.
            other_tenant = await client.post(
                "/api/v1/users",
                json=user_payload(
                    email="otra@globex.com", auth_user_id=user.auth_user_id
                ).model_dump(mode="json"),
                headers=headers_b,
            )
            cross_tenant = await client.get(
                f"/api/v1/users/{created.json()['id']}", headers=headers_b
            )
            authorized = await client.get(
                "/internal/authorization",
                headers={"X-Auth-User-Id": str(auth_user_id)},
            )
            unknown = await client.get(
                "/internal/authorization",
                headers={"X-Auth-User-Id": str(uuid4())},
            )
            missing_header = await client.get("/internal/authorization")
            deactivated = await client.delete(
                f"/api/v1/users/{user.id}", headers=headers_a
            )
            inactive = await client.get(
                "/internal/authorization",
                headers={"X-Auth-User-Id": str(auth_user_id)},
            )

        assert created.status_code == 201
        assert created.json()["tenant_id"] == str(TENANT_A)
        assert duplicate.status_code == 409
        assert other_tenant.status_code == 409
        assert cross_tenant.status_code == 404
        assert missing_header.status_code == 422
        assert unknown.status_code == 404

        assert authorized.status_code == 200
        payload = authorized.json()
        assert payload["tenant_id"] == str(TENANT_A)
        assert payload["user_id"] == str(user.id)
        assert payload["roles"] == ["admin"]
        assert payload["permissions"] == []
        # Sin datos personales: el contrato es solo contexto de autorizacion.
        assert set(payload) == {"user_id", "tenant_id", "roles", "permissions"}
        assert "email" not in payload
        assert "name" not in payload

        assert deactivated.status_code == 200
        assert deactivated.json()["status"] == "inactive"
        assert inactive.status_code == 403
    finally:
        app.dependency_overrides.clear()
