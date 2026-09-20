from logging.config import fileConfig
from alembic import context
from sqlalchemy import create_engine, pool
from google.cloud.sql.connector import Connector, IPTypes

from src.models import Base
from src.settings import settings

config = context.config
if config.config_file_name:
    fileConfig(config.config_file_name)
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=settings.alembic_database_url or settings.database_url.replace(
            "+asyncpg", "+psycopg"
        ),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    if settings.cloud_sql_instance_connection_name:
        connector = Connector()

        def getconn():
            return connector.connect(
                settings.cloud_sql_instance_connection_name,
                "pg8000",
                user=settings.db_user,
                password=settings.db_password or settings.postgres_password,
                db=settings.db_name,
                ip_type=(
                    IPTypes.PRIVATE
                    if settings.db_ip_type.upper() == "PRIVATE"
                    else IPTypes.PUBLIC
                ),
            )

        connectable = create_engine(
            "postgresql+pg8000://", creator=getconn, poolclass=pool.NullPool
        )
    else:
        url = settings.alembic_database_url or settings.database_url.replace(
            "+asyncpg", "+psycopg"
        )
        connectable = create_engine(url, poolclass=pool.NullPool)
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()
    connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()