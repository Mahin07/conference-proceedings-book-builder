from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://cbm_dev:cbm_dev_password_change_me@localhost:5432/conferencebookmanager"
    jwt_secret: str = "development-only-secret-change-before-use-123456"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    frontend_origin: str = "http://localhost:3000"
    app_environment: str = "production"
    public_registration_enabled: bool = False
    platform_admin_bootstrap_enabled: bool = False
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
