from logging.config import fileConfig

from alembic import context
from sqlalchemy import URL, create_engine, pool

from src.models import Base
from src.settings import settings

config = context.config
if config.config_file_name:
    fileConfig(config.config_file_name)
target_metadata = Base.metadata


def alembic_url() -> str | URL:
    """URL de conexion para Alembic (ADR-005): explicita -> partes `DB_*`."""
    if settings.alembic_database_url:
        return settings.alembic_database_url
    if settings.database_url:
        return settings.database_url.replace("+asyncpg", "+psycopg")
    return settings.database_connection_url("postgresql+psycopg")


def run_migrations_offline() -> None:
    context.configure(url=alembic_url(), target_metadata=target_metadata, literal_binds=True, dialect_opts={"paramstyle": "named"}, version_table="auth_alembic_version")
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = create_engine(alembic_url(), poolclass=pool.NullPool)
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, version_table="auth_alembic_version")
        with context.begin_transaction():
            context.run_migrations()
    connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()