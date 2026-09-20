from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from google.cloud.sql.connector import Connector, IPTypes

from src.settings import settings

connector: Connector | None = None


def ip_type() -> IPTypes:
    return IPTypes.PRIVATE if settings.db_ip_type.upper() == "PRIVATE" else IPTypes.PUBLIC


if settings.cloud_sql_instance_connection_name:
    connector = Connector()

    async def cloud_sql_creator():
        assert connector is not None
        return await connector.connect_async(
            settings.cloud_sql_instance_connection_name,
            "asyncpg",
            user=settings.db_user,
            password=settings.db_password or settings.postgres_password,
            db=settings.db_name,
            ip_type=ip_type(),
        )

    engine = create_async_engine(
        "postgresql+asyncpg://",
        async_creator=cloud_sql_creator,
        pool_pre_ping=True,
    )
elif settings.database_url:
    engine = create_async_engine(settings.database_url, pool_pre_ping=True)
else:
    engine = create_async_engine(
        settings.database_connection_url("postgresql+asyncpg"), pool_pre_ping=True
    )

session_factory = async_sessionmaker(engine, expire_on_commit=False)


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    async with session_factory() as session:
        yield session
