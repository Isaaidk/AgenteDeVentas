from collections.abc import AsyncIterator
from uuid import uuid4

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from src.main import app
from src.models import Base
from src.schemas import LoginRequest, RegisterRequest
from src.security import InvalidTokenError, create_access_token, decode_access_token
from src.service import AuthService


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


@pytest.mark.asyncio
async def test_register_login_refresh_and_logout(session: AsyncSession) -> None:
    service = AuthService(session)
    register = await service.register(
        RegisterRequest(email="owner@example.com", password="correct-password")
    )
    login = await service.login(
        LoginRequest(email="owner@example.com", password="correct-password")
    )
    refreshed = await service.refresh(login.refresh_token)

    assert register.user_id == login.user_id == refreshed.user_id
    assert login.access_token != refreshed.access_token

    await service.logout(refreshed.refresh_token)
    with pytest.raises(LookupError):
        await service.refresh(refreshed.refresh_token)


@pytest.mark.asyncio
async def test_invalid_password_is_rejected(session: AsyncSession) -> None:
    service = AuthService(session)
    await service.register(
        RegisterRequest(email="user@example.com", password="correct-password")
    )

    with pytest.raises(LookupError):
        await service.login(
            LoginRequest(email="user@example.com", password="wrong-password")
        )


def test_decode_access_token_roundtrip() -> None:
    user_id = uuid4()

    assert decode_access_token(create_access_token(user_id)) == user_id


def test_decode_access_token_rejects_garbage() -> None:
    with pytest.raises(InvalidTokenError):
        decode_access_token("not-a-jwt")


def test_decode_access_token_rejects_tampered_signature() -> None:
    header, payload, signature = create_access_token(uuid4()).split(".")
    tampered = f"{header}.{payload}.{signature[:-2]}xx"

    with pytest.raises(InvalidTokenError):
        decode_access_token(tampered)


@pytest.mark.asyncio
async def test_authorize_endpoint_validates_bearer_token() -> None:
    token = create_access_token(uuid4())
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        ok = await client.get(
            "/internal/authorize", headers={"Authorization": f"Bearer {token}"}
        )
        missing = await client.get("/internal/authorize")
        invalid = await client.get(
            "/internal/authorize", headers={"Authorization": "Bearer not-a-jwt"}
        )

    assert ok.status_code == 200
    assert ok.headers["x-user-id"]
    assert missing.status_code == 401
    assert invalid.status_code == 401