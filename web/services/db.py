"""
SQLite 数据库连接与初始化。
"""

import sqlite3

from flask import g

from core import config as app_config


def init_db() -> None:
    """创建用户状态表（如果不存在）并写入默认偏好。"""
    db = sqlite3.connect(str(app_config.DB_PATH))
    db.execute("PRAGMA journal_mode=WAL")
    db.executescript("""
        CREATE TABLE IF NOT EXISTS watchlist (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            movie_title TEXT NOT NULL,
            movie_url TEXT NOT NULL UNIQUE,
            added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            watched INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS user_preferences (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS user_profile (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS kv_store (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_at REAL NOT NULL
        );
        CREATE TABLE IF NOT EXISTS ai_chat_history (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            messages TEXT NOT NULL DEFAULT '[]',
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)
    db.execute(
        "INSERT OR IGNORE INTO user_preferences (key, value) VALUES ('family_mode', 'false')"
    )
    db.execute(
        "INSERT OR IGNORE INTO user_preferences (key, value) VALUES (?, ?)",
        ("excluded_genres", app_config.DEFAULT_EXCLUDED_GENRES),
    )
    db.execute("INSERT OR IGNORE INTO user_profile (key, value) VALUES ('profile', '{}')")
    db.commit()
    db.close()


def get_db() -> sqlite3.Connection:
    """获取数据库连接（请求级缓存）。"""
    if "db" not in g:
        g.db = sqlite3.connect(str(app_config.DB_PATH))
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA journal_mode=WAL")
    return g.db


def close_db(exception=None) -> None:
    """关闭请求级数据库连接。"""
    db = g.pop("db", None)
    if db is not None:
        db.close()
