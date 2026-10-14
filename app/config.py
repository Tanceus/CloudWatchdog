from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://watchdog:watchdog@localhost:5432/watchdog"
    redis_url: str = "redis://localhost:6379/0"
    cpu_alert_threshold: float = 80.0
    memory_alert_threshold: float = 80.0
    disk_alert_threshold: float = 90.0
    cache_ttl_seconds: int = 60
    check_timeout_seconds: float = 5.0


settings = Settings()
