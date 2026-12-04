import os
from pathlib import Path

from dotenv import load_dotenv

# backend/.env, no matter where the server is launched from
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

CONTACT_EMAIL = os.getenv("CONTACT_EMAIL", "")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
