from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from src.settings import settings

# Precedencia (ADR-005): `DATABASE_URL` explicita -> partes `DB_*`.
if settings.database_url:
    engine = create_async_engine(settings.database_url, pool_pre_ping=True)
else:
    engine = create_async_engine(
        settings.database_connection_url("postgresql+asyncpg"), pool_pre_ping=True
    )
session_factory = async_sessionmaker(engine, expire_on_commit=False)


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    async with session_factory() as session:
        yield session