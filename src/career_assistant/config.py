"""Настройки бота. Читаются из переменных окружения и файла .env."""
import re

from pydantic import ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # --- Telegram ---
    bot_token: str
    admin_telegram_id: int = 0
    proxy_url: str | None = None  # например socks5://user:pass@host:1080

    # --- ИИ (любой OpenAI-совместимый API) ---
    openrouter_api_key: str | None = None
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_model: str = "google/gemini-2.0-flash-exp:free"

    # --- Источники вакансий ---
    enabled_sources: str = "hh,remoteok"  # через запятую
    hh_user_agent: str = "CareerAssistantBot/1.0 (your-email@example.com)"
    hh_token: str | None = None
    user_agent: str = "Mozilla/5.0 (compatible; CareerBot/1.0)"  # для RemoteOK

    # --- Общее ---
    log_level: str = "INFO"
    db_path: str = "data/career_bot.db"
    timezone: str = "Europe/Moscow"

    temp_vacancy_ttl_days: int = 7
    sent_vacancy_ttl_days: int = 60
    backup_dir: str = "data/backups"
    backup_keep_days: int = 14
    default_notify_hour: int = 10
    vacancies_page_size: int = 5
    search_limit: int = 5
    max_vacancies_per_notification: int = 5

    @field_validator("bot_token")
    @classmethod
    def validate_bot_token(cls, value: str) -> str:
        value = value.strip()
        if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", value):
            raise ValueError("Invalid Telegram token")
        return value

    @property
    def sources_list(self) -> list[str]:
        return [s.strip().lower() for s in self.enabled_sources.split(",") if s.strip()]


try:
    settings = Settings()
except ValidationError:  # Не выводим значения настроек или токен.
    raise SystemExit(
        "❌ Проверьте BOT_TOKEN и другие значения в .env.\n"
        "Скопируйте .env.example в .env и впишите токен от @BotFather."
    ) from None
