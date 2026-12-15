import sqlite3
from pathlib import Path
from .config import DATABASE_PATH

DB_PATH = DATABASE_PATH

def connect():
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    return db

def init_db():
    with connect() as db:
        db.execute('''CREATE TABLE IF NOT EXISTS bots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL, username TEXT NOT NULL, token_enc TEXT NOT NULL,
            template TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )''')
        db.execute('''CREATE TABLE IF NOT EXISTS uploads (
            id INTEGER PRIMARY KEY AUTOINCREMENT, filename TEXT NOT NULL,
            stored_path TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending_review',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )''')
        db.execute('''CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE COLLATE NOCASE,
            password_hash TEXT NOT NULL,
            active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )''')
        cols = {r[1] for r in db.execute("PRAGMA table_info(bots)").fetchall()}
        if "owner_user_id" not in cols:
            db.execute("ALTER TABLE bots ADD COLUMN owner_user_id INTEGER REFERENCES users(id)")
