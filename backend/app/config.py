import os
from pathlib import Path

from dotenv import load_dotenv

# backend/.env, no matter where the server is launched from
load_dotenv(Path(__file__).resolve().parent.parent / ".env")


def _int_env(name: str, default: int) -> int:
    """Read an integer env var, falling back to a default when unset/invalid."""
    try:
        return int(os.getenv(name, ""))
    except ValueError:
        return default


CONTACT_EMAIL = os.getenv("CONTACT_EMAIL", "")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "ALLOWED_ORIGINS",
        "http://localhost:8501,http://127.0.0.1:8501,http://localhost:3000",
    ).split(",")
    if origin.strip()
]

SOURCE_TIMEOUT = _int_env("SOURCE_TIMEOUT", 15)
CACHE_TTL = _int_env("CACHE_TTL", 3600)
CACHE_MAX = _int_env("CACHE_MAX", 256)
MAX_PER_SOURCE = _int_env("MAX_PER_SOURCE", 20)
