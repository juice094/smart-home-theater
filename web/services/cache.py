"""
通用 KV 缓存层。

基于 SQLite kv_store 表实现，不引入 Redis 等外部依赖。
适用于 TVBox 搜索/解析结果、电影洞察、大屏聚合等中小体积数据。
"""

import json
import logging
from typing import Any

from web.services.db import get_db

logger = logging.getLogger(__name__)


def cache_get(key: str, ttl: int) -> Any | None:
    """读取缓存。若 key 不存在或已过期，返回 None。"""
    try:
        db = get_db()
        row = db.execute("SELECT value, updated_at FROM kv_store WHERE key = ?", (key,)).fetchone()
        if row is None:
            return None
        import time

        if time.time() - row["updated_at"] > ttl:
            return None
        return json.loads(row["value"])
    except Exception:
        logger.exception("读取缓存失败: %s", key)
        return None


def cache_set(key: str, value: Any) -> None:
    """写入缓存。"""
    try:
        db = get_db()
        import time

        db.execute(
            "INSERT OR REPLACE INTO kv_store (key, value, updated_at) VALUES (?, ?, ?)",
            (key, json.dumps(value, ensure_ascii=False), time.time()),
        )
        db.commit()
    except Exception:
        logger.exception("写入缓存失败: %s", key)


def cache_delete(key: str) -> None:
    """删除指定缓存。"""
    try:
        db = get_db()
        db.execute("DELETE FROM kv_store WHERE key = ?", (key,))
        db.commit()
    except Exception:
        logger.exception("删除缓存失败: %s", key)


def cache_delete_prefix(prefix: str) -> int:
    """删除匹配前缀的所有缓存，返回删除条数。"""
    try:
        db = get_db()
        cursor = db.execute("DELETE FROM kv_store WHERE key LIKE ?", (f"{prefix}%",))
        db.commit()
        return cursor.rowcount
    except Exception:
        logger.exception("按前缀删除缓存失败: %s", prefix)
        return 0
