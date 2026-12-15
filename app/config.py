"""Central paths for the compact SOJIB BOT HOSTING layout."""
import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
APP_DIR = PROJECT_ROOT / "app"
ASSETS_DIR = PROJECT_ROOT / "assets"
STATIC_DIR = ASSETS_DIR
TEMPLATES_DIR = ASSETS_DIR

# Runtime folders are created automatically; they do not need to be made in GitHub.
UPLOAD_DIR = PROJECT_ROOT / "uploads_pending"
DATABASE_PATH = os.getenv("DATABASE_PATH", str(PROJECT_ROOT / "sojib.db"))

LOGO_FILE = ASSETS_DIR / "sojib.png"
MUSIC_FILE = ASSETS_DIR / "158_music.mp3"
LOGO_URL = "/static/sojib.png"
MUSIC_URL = "/static/158_music.mp3"
MAX_UPLOAD_BYTES = 5 * 1024 * 1024

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
Path(DATABASE_PATH).parent.mkdir(parents=True, exist_ok=True)
