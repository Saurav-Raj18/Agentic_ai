"""
config/settings.py
──────────────────
Loads and validates all settings from the .env file.
All other modules import from here — single source of truth.
"""
import os
from dotenv import load_dotenv

load_dotenv()

def _require(key: str) -> str:
    val = os.getenv(key)
    if not val:
        raise EnvironmentError(
            f"Missing required environment variable: {key}\n"
            f"Copy .env.example to .env and fill in your values."
        )
    return val

# ── LLM ────────────────────────────────────────────────────────────────────────
OPENAI_API_KEY: str = _require("OPENAI_API_KEY")
OPENAI_MODEL: str   = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

# ── News ───────────────────────────────────────────────────────────────────────
NEWS_API_KEY: str           = _require("NEWS_API_KEY")
NEWS_TOPICS: list[str]      = [t.strip() for t in os.getenv("NEWS_TOPICS", "technology,AI").split(",")]
MAX_ARTICLES_PER_TOPIC: int = int(os.getenv("MAX_ARTICLES_PER_TOPIC", "5"))

# ── Trends ─────────────────────────────────────────────────────────────────────
TRENDS_KEYWORDS: list[str] = [k.strip() for k in os.getenv("TRENDS_KEYWORDS", "AI,Python").split(",")]
TRENDS_COUNTRY: str        = os.getenv("TRENDS_COUNTRY", "IN")

# ── Email ──────────────────────────────────────────────────────────────────────
SENDER_EMAIL: str       = _require("SENDER_EMAIL")
SENDER_PASSWORD: str    = _require("SENDER_APP_PASSWORD")
RECIPIENT_EMAIL: str    = _require("RECIPIENT_EMAIL")
SMTP_HOST: str          = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT: int          = int(os.getenv("SMTP_PORT", "587"))

# ── Scheduling ─────────────────────────────────────────────────────────────────
DAILY_RUN_TIME: str = os.getenv("DAILY_RUN_TIME", "08:00")