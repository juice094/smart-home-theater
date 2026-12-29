"""
TVBox 源服务：配置管理、搜索、详情、解析。
"""

import hashlib
import json
import logging

from core import config as app_config
from web.services import cache as cache_service

logger = logging.getLogger(__name__)

CONFIG_PATH = app_config.WEB_DATA_DIR / "tvbox_config.json"

# 延迟导入引擎，避免顶层循环导入
_tvbox_engine = None


def _engine():
    global _tvbox_engine
    if _tvbox_engine is None:
        try:
            from sources.tvbox import engine as tvbox_engine

            _tvbox_engine = tvbox_engine
        except ImportError:
            import tvbox_engine as _tvbox_engine
    return _tvbox_engine


def get_config():
    """获取 TVBox 配置对象。"""
    return _engine().get_config()


def _detail_cache_key(source_key: str, vod_id: str) -> str:
    return f"tvbox_detail:{source_key}:{vod_id}"


def cache_detail(source_key: str, vod_id: str, data: dict) -> None:
    """缓存 TVBox 详情。"""
    cache_service.cache_set(_detail_cache_key(source_key, vod_id), data)


def get_cached_detail(source_key: str, vod_id: str) -> dict | None:
    """读取缓存的 TVBox 详情。"""
    return cache_service.cache_get(
        _detail_cache_key(source_key, vod_id), app_config.TVBOX_DETAIL_CACHE_TTL
    )


def get_config_status() -> dict:
    """返回当前配置状态。"""
    cfg = get_config()
    return {
        "loaded": cfg.loaded,
        "source_count": len(cfg.raw.get("sites", [])),
        "cms_searchable": len(cfg.list_sources(only_cms=True, only_searchable=True)),
        "config_path": str(CONFIG_PATH),
    }


def load_config(url: str | None = None, raw: str | None = None) -> tuple[bool, str | None]:
    """从 URL 或原始文本加载 TVBox 配置。返回 (是否成功, 错误信息)。"""
    cfg = get_config()
    if url:
        ok = cfg.load_from_url(url)
    elif raw:
        ok = cfg.load_from_text(raw)
    else:
        return False, "缺少 url 或 raw 参数"

    if not ok:
        return False, "配置加载失败，请检查 JSON 格式或 URL 可访问性"
    return True, None


def list_sources() -> tuple[bool, list[dict]]:
    """返回可搜索 CMS 源列表。"""
    cfg = get_config()
    if not cfg.loaded:
        return False, []
    return True, cfg.list_sources(only_cms=True, only_searchable=True)


def _search_cache_key(q: str, source_key: str | None) -> str:
    return f"tvbox_search:{source_key or 'all'}:{q}"


def search_vod(q: str, source_key: str | None = None) -> tuple[list[dict] | None, str | None]:
    """搜索影片。返回 (结果, 错误信息)。命中缓存时直接返回。"""
    cfg = get_config()
    if not cfg.loaded:
        return None, "TVBox 配置未加载"

    cache_key = _search_cache_key(q, source_key)
    cached = cache_service.cache_get(cache_key, app_config.TVBOX_SEARCH_CACHE_TTL)
    if cached is not None:
        return cached, None

    try:
        results = cfg.search(q, source_key=source_key)
    except Exception as e:
        logger.exception("TVBox 搜索失败")
        return None, f"搜索失败: {e}"

    cache_service.cache_set(cache_key, results)
    return results, None


def get_vod_detail(source_key: str, vod_id: str) -> tuple[dict | None, str | None]:
    """获取影片详情，优先读缓存。"""
    cfg = get_config()
    if not cfg.loaded:
        return None, "TVBox 配置未加载"

    cached = get_cached_detail(source_key, vod_id)
    if cached:
        return cached, None

    try:
        data = cfg.detail(source_key, vod_id)
    except Exception as e:
        logger.exception("TVBox 详情获取失败")
        return None, f"详情获取失败: {e}"

    if data:
        cache_detail(source_key, vod_id, data)
    return data, None


def _resolve_cache_key(url: str) -> str:
    return f"tvbox_resolve:{hashlib.md5(url.encode('utf-8')).hexdigest()}"


def resolve_play_url(url: str) -> tuple[str | None, str | None]:
    """解析播放 URL。命中缓存时直接返回。"""
    cache_key = _resolve_cache_key(url)
    cached = cache_service.cache_get(cache_key, app_config.TVBOX_RESOLVE_CACHE_TTL)
    if cached is not None:
        return cached, None

    cfg = get_config()
    try:
        resolved = cfg.resolve_play_url(url)
    except Exception as e:
        logger.exception("TVBox 解析失败")
        return None, f"解析失败: {e}"

    if resolved:
        cache_service.cache_set(cache_key, resolved)
    return resolved, None


def get_community_sources() -> dict:
    """返回社区源列表，优先读本地文件。"""
    example = {
        "note": "互联网公开源示例，不保证持续可用，请自行甄别。",
        "sources": app_config.TVBOX_COMMUNITY_SOURCES,
    }
    try:
        path = app_config.WEB_DATA_DIR / "tvbox_community_sources.json"
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            return {
                "note": data.get("note", example["note"]),
                "sources": list(data.get("sources", [])),
            }
    except Exception as e:
        logger.exception("读取 TVBox 社区源失败: %s", e)
    return example
