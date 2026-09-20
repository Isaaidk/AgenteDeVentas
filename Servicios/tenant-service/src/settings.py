from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    service_name: str = "tenant-service"
    port: int = 8000
    database_url: str = "sqlite+aiosqlite:///:memory:"
    alembic_database_url: str | None = None
    cloud_sql_instance_connection_name: str | None = None
    db_user: str = "postgres"
    db_password: str | None = None
    postgres_password: str | None = None
    db_name: str = "postgres"
    db_ip_type: str = "PUBLIC"
    tenant_id: str | None = None

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()