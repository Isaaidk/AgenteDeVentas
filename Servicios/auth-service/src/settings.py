from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    # Precedencia (ADR-005): `DATABASE_URL` explicita -> partes `DB_*`.
    # Sin default SQLite: no debe ganar en silencio sobre las partes.
    database_url: str | None = None
    alembic_database_url: str | None = None
    db_host: str = "localhost"
    db_port: int = 5432
    db_user: str = "postgres"
    db_password: str | None = None
    postgres_password: str | None = None
    db_name: str = "postgres"
    jwt_secret_key: str = "development-only-secret"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 15
    refresh_token_days: int = 30

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    def database_connection_url(self, driver: str) -> URL:
        """URL construida con partes separadas, nunca por interpolacion (ADR-005)."""
        return URL.create(
            driver,
            username=self.db_user,
            password=self.db_password or self.postgres_password,
            host=self.db_host,
            port=self.db_port,
            database=self.db_name,
        )


settings = Settings()