"""
用户状态相关 REST API 路由：收藏夹、偏好、画像、AI 聊天记录。
"""

from flask import Blueprint, jsonify, request

from web.services import user as user_service

bp = Blueprint("api_users", __name__)


@bp.route("/api/watchlist", methods=["GET", "POST"])
def api_watchlist():
    if request.method == "GET":
        return jsonify(user_service.get_watchlist())

    data = request.get_json(silent=True) or {}
    result, status = user_service.add_watchlist(
        data.get("movie_title", "").strip(),
        data.get("movie_url", "").strip(),
    )
    return jsonify(result), status


@bp.route("/api/watchlist/<int:item_id>", methods=["DELETE"])
def api_watchlist_delete(item_id: int):
    return jsonify(user_service.delete_watchlist(item_id))


@bp.route("/api/preferences", methods=["GET", "PUT"])
def api_preferences():
    if request.method == "GET":
        return jsonify(user_service.get_preferences())

    data = request.get_json(silent=True) or {}
    return jsonify(user_service.update_preferences(data))


@bp.route("/api/user-profile", methods=["GET", "PUT"])
def api_user_profile():
    if request.method == "GET":
        return jsonify(user_service.get_user_profile())

    data = request.get_json(silent=True) or {}
    user_service.update_user_profile(data)
    return jsonify({"updated": True, "profile": user_service.get_user_profile()})


@bp.route("/api/ai/chat-history", methods=["GET", "POST"])
def api_ai_chat_history():
    """AI 聊天记录云端同步：GET 读取，POST 保存。"""
    if request.method == "GET":
        return jsonify({"messages": user_service.get_ai_chat_history()})

    data = request.get_json(silent=True) or {}
    messages = data.get("messages", [])
    if not isinstance(messages, list):
        return jsonify({"error": "messages 必须是数组"}), 400
    result, status = user_service.save_ai_chat_history(messages)
    return jsonify(result), status
