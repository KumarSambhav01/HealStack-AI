from functools import lru_cache
import json
from typing import Annotated, List

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    PROJECT_NAME: str = "HealStack AI"
    PROJECT_VERSION: str = "1.0.0"

    # The database: either these parts, or the whole address of a database in
    # the cloud, which wins if both are there.
    POSTGRES_SERVER: str = ""
    POSTGRES_PORT: int = 5432
    POSTGRES_USER: str = ""
    POSTGRES_PASSWORD: str = ""
    POSTGRES_DB: str = ""
    DATABASE_URL: str = ""

    # Everything below has a default. Add a line to .env only to change it.

    # Off when HealStack runs at a hosting service. Its machine belongs to
    # someone else, so there is nothing to watch or heal. Checking the
    # backends of users works all the same.
    MONITOR_THIS_SERVER: bool = True

    # When the website runs somewhere else, for example at Vercel, both sides
    # know this secret. Requests that don't come from the website are refused.
    PROXY_SECRET: str = ""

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

    # Readings older than this are deleted once a day.
    KEEP_READINGS_DAYS: int = 90

    # Public accounts. Everyone can sign up while this is true, so it is off
    # until the owner decides otherwise.
    SIGN_UP_OPEN: bool = False
    MAX_BACKENDS_PER_USER: int = 5
    KEEP_CHECKS_DAYS: int = 30
    # Shown on the privacy page
    CONTACT_EMAIL: str = ""

    # Lets HealStack check addresses inside your own network. Never turn this
    # on when other people can sign up: they could look around in there.
    ALLOW_PRIVATE_ADDRESSES: bool = False

    # The addresses HealStack is opened at. The first one is used for links in
    # alerts. Changes from any other website are refused.
    ALLOWED_ORIGINS: Annotated[List[str], NoDecode] = Field(
        default=[
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "http://localhost:8000",
            "http://127.0.0.1:8000"
        ],
        min_length=1
    )

    # Set to true when HealStack is opened through https://
    COOKIE_SECURE: bool = False

    # Alerts by Telegram
    TELEGRAM_BOT_TOKEN: str = ""
    TELEGRAM_CHAT_ID: str = ""

    # Alerts by email
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_STARTTLS: bool = True
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    ALERT_EMAIL_FROM: str = ""
    ALERT_EMAIL_TO: str = ""

    # A language model for incident summaries: any service or local program
    # that offers an OpenAI-compatible API.
    AI_BASE_URL: str = ""
    AI_MODEL: str = ""
    AI_API_KEY: str = ""
    AI_TIMEOUT_SECONDS: int = 120

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @field_validator("ALLOWED_ORIGINS", mode="before")
    @classmethod
    def split_origins(cls, value):
        """Accepts ["https://a", "https://b"] and also https://a, https://b"""
        if isinstance(value, str):
            text = value.strip()
            value = (
                json.loads(text) if text.startswith("[") else text.split(",")
            )
        return [v.strip().rstrip("/") for v in value if v.strip()]

    @model_validator(mode="after")
    def check_database(self):
        parts = (self.POSTGRES_SERVER, self.POSTGRES_USER, self.POSTGRES_DB)
        if not self.DATABASE_URL and not all(parts):
            raise ValueError(
                "No database is set. Copy .env.example to .env, or set "
                "DATABASE_URL."
            )
        return self


@lru_cache
def get_settings():
    return Settings()


settings = get_settings()
