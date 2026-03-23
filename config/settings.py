import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent

BOT_TOKEN = os.environ["BOT_TOKEN"]
GOOGLE_CREDENTIALS_PATH = Path(os.getenv("GOOGLE_CREDENTIALS_PATH", "credentials.json"))
SPREADSHEET_ID = os.environ["SPREADSHEET_ID"]

# Whitelist: comma-separated Telegram user IDs, e.g. "123456,789012"
# Leave empty to allow everyone (not recommended for production)
_raw = os.getenv("ALLOWED_USERS", "")
ALLOWED_USERS: frozenset[int] = frozenset(
    int(uid.strip()) for uid in _raw.split(",") if uid.strip().isdigit()
)

# Admin ID for silent security notifications (set ADMIN_ID= in .env)
ADMIN_ID: int = int(os.getenv("ADMIN_ID", "0"))
