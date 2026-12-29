"""
电影数据加载与缓存。
"""

import csv
import re
import threading
import time

from core import config as app_config

# 模块级缓存，避免每次请求重复读取 CSV
_movies_cache: list[dict] | None = None
_movies_cache_time: float = 0.0
_movies_cache_lock = threading.Lock()


def load_csv(name: str) -> list[dict]:
    """加载单个 CSV 数据集。"""
    path = app_config.WEB_DATA_DIR / f"{name}.csv"
    if not path.exists():
        return []
    with open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def _canonical_key(m: dict) -> str:
    """生成去重键：片名|年份|首位导演。

    ponytail: 仅用于加载时防御性去重，避免同名不同版本被错误合并。
    导演字段只保留中文字符，防止同一导演因附带英文名或空格差异产生不同键。
    """
    title = str(m.get("片名", "")).strip().replace("|", " ")
    year = ""
    year_raw = str(m.get("年份", "")).strip()
    if year_raw:
        m_year = re.search(r"(\d{4})", year_raw)
        if m_year:
            year = m_year.group(1)
    director_raw = str(m.get("导演", "")).strip().split("/")[0].strip()
    # 去除从首个空格开始的后缀（通常是附带英文名），再保留中文字符与中文间隔号
    director_clean = re.sub(r"\s+.*$", "", director_raw)
    director = "".join(re.findall(r"[\u4e00-\u9fff·]+", director_clean))
    return f"{title}|{year}|{director}"


def load_movies(refresh: bool = False) -> list[dict]:
    """加载用于展示的全量电影数据（默认只加载信息完整的电影）。

    线程安全：多线程并发刷新时，只有第一个线程执行 CSV 加载，其他等待。
    """
    global _movies_cache, _movies_cache_time
    now = time.time()
    ttl = app_config.MOVIES_CACHE_TTL
    if refresh or _movies_cache is None or (now - _movies_cache_time > ttl):
        with _movies_cache_lock:
            # 双重检查：可能在等待锁期间已被其他线程刷新
            now2 = time.time()
            if not refresh and _movies_cache is not None and (now2 - _movies_cache_time <= ttl):
                return _movies_cache
            data = load_csv("movies_complete") or load_csv("movies_full")
            # ponytail: 防御性去重——按 片名|年份|首位导演 保留首次出现，
            # 避免上游 CSV 合并时产生重复 ID，同时保留同名不同版本。
            seen_keys = set()
            data = [
                m
                for m in data
                if _canonical_key(m) not in seen_keys and not seen_keys.add(_canonical_key(m))
            ]
            for i, m in enumerate(data):
                m["_id"] = i
            _movies_cache = data
            _movies_cache_time = now2
    return _movies_cache


def clear_movies_cache() -> None:
    """清除电影数据缓存。"""
    global _movies_cache, _movies_cache_time
    _movies_cache = None
    _movies_cache_time = 0.0
