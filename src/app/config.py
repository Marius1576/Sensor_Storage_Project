from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Sensor Storage System"
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/sensors_db"
    api_key: str = "change-me-in-production"

    raw_retention_days: int = 7
    minute_retention_days: int = 90
    hour_retention_days: int = 730
    day_retention_days: int = 3650

    rollup_interval_seconds: int = 60


settings = Settings()
