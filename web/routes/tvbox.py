"""
TVBox 相关 API 路由。
"""

from flask import Blueprint, jsonify, request

from web.services import tvbox as tvbox_service

bp = Blueprint("tvbox", __name__)


@bp.route("/api/tvbox/config", methods=["GET"])
def api_tvbox_config_get():
    return jsonify(tvbox_service.get_config_status())


@bp.route("/api/tvbox/config", methods=["POST"])
def api_tvbox_config_post():
    data = request.get_json(silent=True) or {}
    url = (data.get("url") or "").strip()
    raw = data.get("raw")
    if isinstance(raw, dict):
        raw = __import__("json").dumps(raw, ensure_ascii=False)
    raw = (raw or "").strip()

    ok, error = tvbox_service.load_config(url=url or None, raw=raw or None)
    if not ok:
        return jsonify({"error": error}), 400

    return jsonify(tvbox_service.get_config_status())


@bp.route("/api/tvbox/sources", methods=["GET"])
def api_tvbox_sources():
    loaded, sources = tvbox_service.list_sources()
    if not loaded:
        return jsonify({"sources": [], "loaded": False})
    return jsonify({"loaded": True, "sources": sources})


@bp.route("/api/tvbox/search", methods=["GET"])
def api_tvbox_search():
    q = (request.args.get("q", "") or "").strip()
    source_key = request.args.get("source") or None
    if not q:
        return jsonify({"error": "缺少 q 参数"}), 400

    results, error = tvbox_service.search_vod(q, source_key=source_key)
    if error:
        return jsonify({"error": error}), 502 if "失败" in error else 503
    return jsonify({"query": q, "source": source_key, "results": results})


@bp.route("/api/tvbox/detail", methods=["GET"])
def api_tvbox_detail():
    source_key = request.args.get("source")
    vod_id = request.args.get("vod_id")
    if not source_key or not vod_id:
        return jsonify({"error": "缺少 source 或 vod_id 参数"}), 400

    data, error = tvbox_service.get_vod_detail(source_key, vod_id)
    if error:
        return jsonify({"error": error}), 503 if "未加载" in error else 502

    cached = tvbox_service.get_cached_detail(source_key, vod_id) is not None and data is not None
    return jsonify({"source": source_key, "vod_id": vod_id, "data": data, "cached": cached})


@bp.route("/api/tvbox/resolve", methods=["GET"])
def api_tvbox_resolve():
    url = request.args.get("url", "").strip()
    if not url:
        return jsonify({"error": "缺少 url 参数"}), 400

    resolved, error = tvbox_service.resolve_play_url(url)
    if error:
        return jsonify({"error": error}), 502
    return jsonify({"input": url, "url": resolved})


@bp.route("/api/tvbox/community-sources", methods=["GET"])
def api_tvbox_community_sources():
    return jsonify(tvbox_service.get_community_sources())
