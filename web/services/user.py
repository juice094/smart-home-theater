"""
用户状态服务：收藏夹、偏好设置、用户画像、家庭模式过滤。
"""

import json
import logging

from web.services.db import get_db

logger = logging.getLogger(__name__)


def get_watchlist() -> list[dict]:
    """返回收藏列表。"""
    db = get_db()
    rows = db.execute("SELECT * FROM watchlist ORDER BY added_at DESC").fetchall()
    return [dict(r) for r in rows]


def add_watchlist(title: str, url: str) -> tuple[dict, int]:
    """添加收藏。返回 (数据, HTTP 状态码)。"""
    if not title:
        return {"error": "movie_title 不能为空"}, 400

    db = get_db()
    existing = db.execute("SELECT * FROM watchlist WHERE movie_url = ?", (url,)).fetchone()
    if existing:
        return dict(existing), 200

    cursor = db.execute(
        "INSERT INTO watchlist (movie_title, movie_url) VALUES (?, ?)",
        (title, url),
    )
    db.commit()
    row = db.execute("SELECT * FROM watchlist WHERE id = ?", (cursor.lastrowid,)).fetchone()
    return dict(row), 201


def delete_watchlist(item_id: int) -> dict:
    """删除收藏。"""
    db = get_db()
    db.execute("DELETE FROM watchlist WHERE id = ?", (item_id,))
    db.commit()
    return {"deleted": item_id}


def get_preferences() -> dict[str, str]:
    """返回所有用户偏好。"""
    db = get_db()
    rows = db.execute("SELECT * FROM user_preferences").fetchall()
    return {r["key"]: r["value"] for r in rows}


def update_preferences(data: dict) -> dict:
    """更新用户偏好。"""
    db = get_db()
    for key, value in data.items():
        if isinstance(value, bool):
            value = "true" if value else "false"
        db.execute(
            "INSERT OR REPLACE INTO user_preferences (key, value, updated_at) "
            "VALUES (?, ?, CURRENT_TIMESTAMP)",
            (key, str(value)),
        )
    db.commit()
    return {"updated": True}


def get_user_profile() -> dict:
    """读取用户画像。"""
    try:
        db = get_db()
        row = db.execute("SELECT value FROM user_profile WHERE key='profile'").fetchone()
        if row and row["value"]:
            return json.loads(row["value"])
    except Exception:
        logger.exception("读取用户画像失败")
    return {}


def update_user_profile(updates: dict) -> None:
    """合并更新用户画像。"""
    try:
        profile = get_user_profile()
        for key, value in updates.items():
            if value is None or value == "":
                profile.pop(key, None)
            else:
                profile[key] = value
        db = get_db()
        db.execute(
            "INSERT OR REPLACE INTO user_profile (key, value, updated_at) "
            "VALUES (?, ?, CURRENT_TIMESTAMP)",
            ("profile", json.dumps(profile, ensure_ascii=False)),
        )
        db.commit()
    except Exception:
        logger.exception("更新用户画像失败")


def is_family_mode() -> bool:
    """家庭模式是否开启。"""
    try:
        db = get_db()
        row = db.execute("SELECT value FROM user_preferences WHERE key='family_mode'").fetchone()
        return row["value"] == "true" if row else False
    except Exception:
        logger.exception("读取家庭模式失败")
        return False


def get_excluded_genres() -> set[str]:
    """返回家庭模式下排除的类型集合。"""
    try:
        db = get_db()
        row = db.execute(
            "SELECT value FROM user_preferences WHERE key='excluded_genres'"
        ).fetchone()
        if row and row["value"]:
            return {g.strip() for g in row["value"].split(",") if g.strip()}
    except Exception:
        logger.exception("读取排除类型失败")
    return set()


def movie_passes_family_mode(movie: dict) -> bool:
    """判断单部电影是否通过家庭模式过滤。"""
    if not is_family_mode():
        return True
    excluded = get_excluded_genres()
    movie_genres = {g.strip() for g in (movie.get("类型", "") or "").split("/")}
    return not (movie_genres & excluded)


# ============================================================
# AI 聊天记录云端同步
# ============================================================


def get_ai_chat_history(limit: int = 100) -> list[dict]:
    """从服务端读取 AI 聊天记录。"""
    try:
        db = get_db()
        row = db.execute(
            "SELECT messages FROM ai_chat_history WHERE id = 1"
        ).fetchone()
        if row and row["messages"]:
            messages = json.loads(row["messages"])
            return messages[-limit:] if isinstance(messages, list) else []
    except Exception:
        logger.exception("读取 AI 聊天记录失败")
    return []


def save_ai_chat_history(messages: list[dict]) -> dict:
    """保存 AI 聊天记录到服务端（保留最近 limit 条）。"""
    try:
        limit = 100
        if not isinstance(messages, list):
            return {"error": "messages 必须是数组"}, 400
        trimmed = messages[-limit:]
        db = get_db()
        db.execute(
            "INSERT OR REPLACE INTO ai_chat_history (id, messages, updated_at) "
            "VALUES (1, ?, CURRENT_TIMESTAMP)",
            (json.dumps(trimmed, ensure_ascii=False),),
        )
        db.commit()
        return {"saved": True}, 200
    except Exception:
        logger.exception("保存 AI 聊天记录失败")
        return {"error": "保存失败"}, 500
