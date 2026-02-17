import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "analitika.db")


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    conn = get_db()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS campaigns (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            source TEXT NOT NULL,
            spend REAL NOT NULL DEFAULT 0,
            impressions INTEGER NOT NULL DEFAULT 0,
            clicks INTEGER NOT NULL DEFAULT 0,
            signups INTEGER NOT NULL DEFAULT 0,
            ftds INTEGER NOT NULL DEFAULT 0,
            created_at TEXT DEFAULT (datetime('now')),
            UNIQUE(date, source)
        );

        CREATE INDEX IF NOT EXISTS idx_campaigns_date ON campaigns(date);
        CREATE INDEX IF NOT EXISTS idx_campaigns_source ON campaigns(source);
        CREATE INDEX IF NOT EXISTS idx_campaigns_date_source ON campaigns(date, source);
    """)
    conn.commit()
    conn.close()
