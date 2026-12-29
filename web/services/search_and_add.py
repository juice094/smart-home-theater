"""联网搜索电影并补充到本地片库。

提供两个主要函数：
  - search_and_preview(title, year): 搜索 TMDB 返回候选预览，不入库
  - add_movie_to_library(title, year, tmdb_id): 把指定 TMDB 电影入库并刷新前端

设计原则：
  - 与 AI 模块解耦：本模块不调用 LLM，只负责搜索/入库
  - 与 MovieStore 对齐：入库走 canonical_key 去重合并
  - 失败安全：任何步骤出错都返回明确错误，不破坏现有 CSV
"""

import os
import sys
from pathlib import Path

# 加载项目根目录 .env
PROJ = Path(__file__).parent.parent.parent
_ENV = PROJ / ".env"
if _ENV.exists():
    try:
        from dotenv import load_dotenv
        load_dotenv(_ENV)
    except ImportError:
        with open(_ENV, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip())

sys.path.insert(0, str(PROJ))
from core import config as app_config
from core.utils import auto_tag
from web.services import enrichment as enrichment_service
from web.services import tmdb_client
from web.services.movies import clear_movies_cache

CRAWLER_DIR = app_config.PROJECT_ROOT / "pipelines" / "movie" / "crawler"
if str(CRAWLER_DIR.parent) not in sys.path:
    sys.path.insert(0, str(CRAWLER_DIR.parent))
from pipelines.movie.core.movie_store import MovieStore  # noqa: E402


def _api_key() -> str:
    return os.environ.get("TMDB_API_KEY", "")


def _effective_key(api_key: str | None = None) -> str:
    """优先使用传入的 key，其次读环境变量。"""
    return (api_key or "").strip() or _api_key()


def search_and_preview(
    title: str,
    year: str | None = None,
    api_key: str | None = None,
    proxy: str | None = None,
) -> dict:
    """在 TMDB 搜索电影，返回候选预览，不入库。

    Args:
        api_key: 可选，优先于环境变量 TMDB_API_KEY
        proxy: 可选，优先于环境变量 HTTP_PROXY

    Returns:
        {
            "ok": True,
            "candidates": [
                {"tmdb_id": int, "title": str, "year": str, "rating": str, "overview": str, "poster_url": str}
            ]
        }
        或 {"ok": False, "error": str}
    """
    effective_key = _effective_key(api_key)
    if not effective_key:
        return {"ok": False, "error": "未配置 TMDB_API_KEY，请在 AI 设置面板或 .env 中设置"}
    if not title or not title.strip():
        return {"ok": False, "error": "片名不能为空"}

    try:
        result = tmdb_client.search_movie(title.strip(), effective_key, year, proxy=proxy)
    except Exception as e:
        return {"ok": False, "error": f"TMDB 搜索失败: {e}"}

    if not result:
        return {"ok": False, "error": f"TMDB 未找到「{title}」"}

    # 返回最多 3 个候选（TMDB 搜索默认返回 20 个，这里取相关度最高的前 3）
    # 但 search_movie 只返回第一个，要多个候选需要额外请求 page=1 并取前 3
    # ponytail: 为简化接口，先返回最佳匹配；后续可扩展为多候选
    tmdb_id = result.get("id")
    overview = (result.get("overview") or "")[:120]
    poster = ""
    if result.get("poster_path"):
        poster = f"{tmdb_client.TMDB_IMAGE}{result['poster_path']}"

    candidate = {
        "tmdb_id": tmdb_id,
        "title": result.get("title", ""),
        "original_title": result.get("original_title", ""),
        "year": str(result.get("release_date", ""))[:4],
        "rating": str(round(result.get("vote_average", 0), 1)),
        "overview": overview,
        "poster_url": poster,
    }
    return {"ok": True, "candidates": [candidate], "best_match": candidate}


def add_movie_to_library(
    title: str | None = None,
    year: str | None = None,
    tmdb_id: int | None = None,
    api_key: str | None = None,
    proxy: str | None = None,
) -> dict:
    """搜索并添加一部电影到本地片库。

    流程：
      1. 若未提供 tmdb_id，先搜索 TMDB 获取最佳匹配
      2. 获取 TMDB 详情
      3. 通过 MovieStore.merge() 入库去重
      4. 触发 analyze.py 重新生成前端数据
      5. 清除电影缓存

    Args:
        api_key: 可选，优先于环境变量 TMDB_API_KEY
        proxy: 可选，优先于环境变量 HTTP_PROXY

    Returns:
        {"ok": True, "movie": {...}, "action": "added"|"merged"}
        或 {"ok": False, "error": str}
    """
    effective_key = _effective_key(api_key)
    if not effective_key:
        return {"ok": False, "error": "未配置 TMDB_API_KEY，请在 AI 设置面板或 .env 中设置"}

    # Step 1: 获取 tmdb_id
    if tmdb_id is None:
        if not title or not title.strip():
            return {"ok": False, "error": "片名和 tmdb_id 至少提供一个"}
        try:
            result = tmdb_client.search_movie(title.strip(), effective_key, year, proxy=proxy)
        except Exception as e:
            return {"ok": False, "error": f"TMDB 搜索失败: {e}"}
        if not result:
            return {"ok": False, "error": f"TMDB 未找到「{title}」"}
        tmdb_id = result.get("id")

    if not tmdb_id:
        return {"ok": False, "error": "无法确定 TMDB ID"}

    # Step 2: 获取详情
    try:
        row = tmdb_client.get_movie_detail(tmdb_id, effective_key, proxy=proxy)
    except Exception as e:
        return {"ok": False, "error": f"TMDB 详情获取失败: {e}"}

    if not row:
        return {"ok": False, "error": f"无法获取 TMDB 电影 {tmdb_id} 的详情"}

    # Step 3: 补充标签
    row["标签"] = auto_tag(
        row.get("评分", ""), row.get("类型", ""), row.get("制片国家", "")
    )

    # Step 4: 入库
    try:
        store = MovieStore()
        action, merged_row = store.merge(row, source="tmdb", source_id=str(tmdb_id))
        store.save()
    except Exception as e:
        return {"ok": False, "error": f"入库失败: {e}"}

    # Step 5: 重新分析
    analyze_result = enrichment_service.trigger_analyze()
    if not analyze_result.get("ok"):
        # 分析失败不影响入库，但返回警告
        return {
            "ok": True,
            "action": action,
            "movie": merged_row,
            "warning": f"分析流程失败: {analyze_result.get('error', '未知错误')}",
        }

    # Step 6: 清除缓存
    clear_movies_cache()
    # 同时清除 RAG 索引缓存
    try:
        from web import rag_engine
        rag_engine.clear_cache()
    except Exception:
        pass

    return {
        "ok": True,
        "action": action,
        "movie": {
            "片名": merged_row.get("片名", ""),
            "年份": merged_row.get("年份", ""),
            "导演": merged_row.get("导演", ""),
            "评分": merged_row.get("评分", ""),
            "详情URL": merged_row.get("详情URL", ""),
        },
    }
