import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    bot_token: str
    reminder_days_before: int
    check_interval_minutes: int
    bot_proxy: str | None


def _load_proxy() -> str | None:
    for key in ("BOT_PROXY", "HTTPS_PROXY", "ALL_PROXY"):
        value = os.getenv(key, "").strip()
        if value:
            return value
    return None


def load_settings() -> Settings:
    token = os.getenv("BOT_TOKEN", "").strip().strip("'\"")
    if not token:
        raise RuntimeError("Укажите BOT_TOKEN в .env (см. .env.example)")

    return Settings(
        bot_token=token,
        reminder_days_before=int(os.getenv("REMINDER_DAYS_BEFORE", "1")),
        check_interval_minutes=int(os.getenv("CHECK_INTERVAL_MINUTES", "30")),
        bot_proxy=_load_proxy(),
    )
