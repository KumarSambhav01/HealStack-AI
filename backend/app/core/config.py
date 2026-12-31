from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    PROJECT_NAME: str
    PROJECT_VERSION: str

    API_V1_STR: str

    POSTGRES_SERVER: str
    POSTGRES_PORT: int
    POSTGRES_USER: str
    POSTGRES_PASSWORD: str
    POSTGRES_DB: str

    BACKEND_HOST: str
    BACKEND_PORT: int

    SECRET_KEY: str
    ALGORITHM: str
    ACCESS_TOKEN_EXPIRE_MINUTES: int

    # Everything below has a default. Add a line to .env only to change it.

    # An incident is opened when usage goes ABOVE these percentages.
    CPU_THRESHOLD: float = 80
    MEMORY_THRESHOLD: float = 90
    DISK_THRESHOLD: float = 90

    # Seconds between monitoring cycles.
    MONITORING_INTERVAL_SECONDS: int = 60

    # An incident is resolved after this many normal readings in a row.
    RECOVERY_READINGS: int = 3

    # HealStack's own temporary folder (runtime/temp). An incident opens above
    # this size, and healing deletes only files older than the minimum age.
    TEMP_FOLDER_LIMIT_MB: int = 50
    TEMP_FILE_MIN_AGE_SECONDS: int = 3600

    # A healing action is stopped after this many seconds.
    HEALING_TIMEOUT_SECONDS: int = 30

    # Protects healing. Created by scripts/create_healing_key.py.
    HEALING_API_KEY: str = ""

    # Websites allowed to call this API from a browser.
    CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    model_config = SettingsConfigDict(env_file=".env")


@lru_cache
def get_settings():
    return Settings()


settings = get_settings()
