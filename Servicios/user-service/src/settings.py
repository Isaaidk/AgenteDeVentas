from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    service_name: str = "user-service"
    port: int = 8000
    # Precedencia (ADR-005): Cloud SQL -> `DATABASE_URL` explicita -> partes `DB_*`.
    # Sin default SQLite: no debe ganar en silencio sobre las partes.
    database_url: str | None = None
    alembic_database_url: str | None = None
    cloud_sql_instance_connection_name: str | None = None
    db_host: str = "localhost"
    db_port: int = 5432
    db_user: str = "postgres"
    db_password: str | None = None
    postgres_password: str | None = None
    db_name: str = "postgres"
    db_ip_type: str = "PUBLIC"
    tenant_id: str | None = None

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    def database_connection_url(self, driver: str) -> URL:
        """URL construida con partes separadas, nunca por interpolacion (ADR-005).

        El engine recibe un objeto `URL`, asi que ningun caracter reservado de la
        contrasena se reinterpreta.
        """
        return URL.create(
            driver,
            username=self.db_user,
            password=self.db_password or self.postgres_password,
            host=self.db_host,
            port=self.db_port,
            database=self.db_name,
        )


settings = Settings()
