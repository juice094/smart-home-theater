"""
管理接口路由：缓存清理、数据刷新、电影补全、TMDB 搜索与添加。
"""

import os
import shutil

from flask import Blueprint, jsonify, request

from core import config as app_config
from web.services import cache as cache_service
from web.services import enrichment as enrichment_service
from web.services import movies as movie_service
from web.services import search_and_add as search_and_add_service

bp = Blueprint("api_admin", __name__)


def _require_admin_token() -> tuple | None:
    """可选的管理接口鉴权。环境变量 ADMIN_TOKEN 存在时要求匹配。"""
    token = os.environ.get("ADMIN_TOKEN")
    if not token:
        return None
    provided = request.headers.get("X-Admin-Token", "")
    if provided != token:
        return jsonify({"error": "未授权"}), 401
    return None


@bp.route("/api/cache/clear", methods=["POST"])
def api_cache_clear():
    """清除应用层缓存（SQLite kv_store）与电影数据缓存。"""
    try:
        data = request.get_json(silent=True) or {}
        scope = data.get("scope", "all")

        if scope in ("all", "movies"):
            movie_service.clear_movies_cache()
        if scope in ("all", "tvbox"):
            cache_service.cache_delete_prefix("tvbox_")
        if scope in ("all", "dashboard"):
            cache_service.cache_delete_prefix("dashboard_data")
        if scope in ("all", "insights"):
            cache_service.cache_delete_prefix("movie_insights:")
        if scope == "poster":
            shutil.rmtree(app_config.POSTER_CACHE_DIR, ignore_errors=True)
            app_config.POSTER_CACHE_DIR.mkdir(parents=True, exist_ok=True)

        return jsonify({"ok": True, "scope": scope})
    except Exception as e:
        import traceback

        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@bp.route("/api/admin/refresh", methods=["POST"])
def api_admin_refresh():
    """后台启动全库刷新/扩展。

    body: {"mode": "analyze" | "crawl" | "deep", "limit": 0, "headless": false}
    """
    err = _require_admin_token()
    if err:
        return err

    data = request.get_json(silent=True) or {}
    mode = data.get("mode", "analyze")
    if mode not in ("analyze", "crawl", "deep"):
        return jsonify({"error": "mode 必须是 analyze / crawl / deep 之一"}), 400

    limit = int(data.get("limit", 0) or 0)
    headless = bool(data.get("headless", False))

    result = enrichment_service.start_refresh(mode=mode, limit=limit, headless=headless)
    return jsonify(result)


@bp.route("/api/admin/refresh/status", methods=["GET"])
def api_admin_refresh_status():
    """获取后台刷新任务状态与日志末尾。"""
    err = _require_admin_token()
    if err:
        return err
    return jsonify(enrichment_service.get_refresh_status())


@bp.route("/api/admin/enrich-movie", methods=["POST"])
def api_admin_enrich_movie():
    """单部电影 API 补全。

    body: {"movie_id": 123} | {"subject_id": "1292052"} | {"title": "肖申克的救赎"}
    """
    err = _require_admin_token()
    if err:
        return err

    data = request.get_json(silent=True) or {}
    movie_id = data.get("movie_id")
    subject_id = data.get("subject_id")
    title = data.get("title")

    if movie_id is None and not subject_id and not title:
        return jsonify({"error": "请提供 movie_id / subject_id / title 之一"}), 400

    try:
        result = enrichment_service.enrich_single_movie(
            movie_id=int(movie_id) if movie_id is not None else None,
            subject_id=str(subject_id).strip() if subject_id else None,
            title=str(title).strip() if title else None,
        )

        if not result.get("ok"):
            return jsonify(result), 502 if "风控" in result.get("error", "") else 404

        # 单部电影补全后，自动触发分析，让前端立刻看到更新
        analyze_result = enrichment_service.trigger_analyze()
        result["analyze"] = analyze_result
        return jsonify(result)
    except Exception as e:
        import traceback

        traceback.print_exc()
        return jsonify({"ok": False, "error": str(e)}), 500


@bp.route("/api/admin/search-preview", methods=["POST"])
def api_admin_search_preview():
    """预览 TMDB 搜索结果，不入库。"""
    err = _require_admin_token()
    if err:
        return err

    data = request.get_json(silent=True) or {}
    title = str(data.get("title", "")).strip()
    year = str(data.get("year", "")).strip() or None
    api_key = str(data.get("tmdb_api_key", "")).strip() or None
    proxy = str(data.get("http_proxy", "")).strip() or None

    if not title:
        return jsonify({"ok": False, "error": "请提供 title"}), 400

    return jsonify(search_and_add_service.search_and_preview(title, year, api_key=api_key, proxy=proxy))


@bp.route("/api/admin/search-and-add", methods=["POST"])
def api_admin_search_and_add():
    """搜索 TMDB 并添加电影到本地片库，随后重新分析刷新前端。"""
    err = _require_admin_token()
    if err:
        return err

    data = request.get_json(silent=True) or {}
    title = str(data.get("title", "")).strip() or None
    year = str(data.get("year", "")).strip() or None
    tmdb_id = data.get("tmdb_id")
    api_key = str(data.get("tmdb_api_key", "")).strip() or None
    proxy = str(data.get("http_proxy", "")).strip() or None
    if tmdb_id is not None:
        try:
            tmdb_id = int(tmdb_id)
        except (ValueError, TypeError):
            return jsonify({"ok": False, "error": "tmdb_id 必须是整数"}), 400

    if not title and tmdb_id is None:
        return jsonify({"ok": False, "error": "请提供 title 或 tmdb_id"}), 400

    try:
        result = search_and_add_service.add_movie_to_library(
            title=title,
            year=year,
            tmdb_id=tmdb_id,
            api_key=api_key,
            proxy=proxy,
        )
        if not result.get("ok"):
            return jsonify(result), 404 if "未找到" in result.get("error", "") else 502
        return jsonify(result)
    except Exception as e:
        import traceback

        traceback.print_exc()
        return jsonify({"ok": False, "error": str(e)}), 500


@bp.route("/api/admin/analyze", methods=["POST"])
def api_admin_analyze():
    """立即触发 analyze.py 重新生成 web/data/。"""
    err = _require_admin_token()
    if err:
        return err
    return jsonify(enrichment_service.trigger_analyze())
