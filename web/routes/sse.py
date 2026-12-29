"""
SSE 流式 AI API 路由。
"""

import logging

from flask import Blueprint, Response, jsonify, request, stream_with_context

from core import config as app_config
from web.services import ai as ai_service
from web.services import cache as cache_service
from web.services import movies as movie_service
from web.services import user as user_service
from web.services.ai.core import _models_url
from web.services.ai.query_expansion import expand_query

# RAG 最低相关度阈值；TF-IDF 分数受语料影响，可后续根据实际效果微调
SMART_RECOMMEND_MIN_SCORE = 0.05

logger = logging.getLogger(__name__)
bp = Blueprint("sse", __name__)


def _ai_available() -> bool:
    """判断当前是否具备 AI 调用条件。"""
    if app_config.AI_MODE == "mock":
        return True
    return any(p.get("enabled") for p in app_config.AI_PROVIDERS)


def _handle_ai_error(e: Exception, action: str = "AI 请求"):
    """把 OpenAI/兼容接口的常见错误转换为友好 HTTP 响应。"""
    cls_name = type(e).__name__
    if cls_name == "BadRequestError":
        return jsonify({"error": f"{action}参数错误：{e}"}), 400
    if cls_name == "AuthenticationError":
        return jsonify({"error": "API Key 无效或已过期，请检查 AI 设置"}), 401
    if cls_name == "RateLimitError":
        return jsonify({"error": "AI 接口限流，请稍后再试"}), 429
    logger.exception("%s失败", action)
    return jsonify({"error": f"{action}失败: {e}"}), 500


def _provider_from_request(data: dict) -> dict | None:
    """从请求体构建实际使用的 provider 配置。

    规则：
    - 若 AI_MODE=mock，直接返回 None（走 mock 实现）
    - 读取 data['provider'] 选择服务商，与 app_config.AI_PROVIDERS 中对应项合并
    - 用户可传入 api_key / base_url / model 覆盖默认值
    - 需要 api_key 的 provider，若服务端未配置且用户未提供，则返回错误说明
    """
    if app_config.AI_MODE == "mock":
        return None

    provider_id = (data.get("provider") or app_config.AI_PROVIDER or "deepseek").strip()
    configured = next((p for p in app_config.AI_PROVIDERS if p["id"] == provider_id and p.get("enabled")), None)
    if configured is None:
        raise ValueError(f"AI 服务商 {provider_id} 未启用或不可用")

    result = {
        "id": configured["id"],
        "name": configured["name"],
        "base_url": (data.get("base_url") or configured.get("base_url", "")).strip(),
        "model": (data.get("model") or configured.get("model", "")).strip().lower(),
    }

    # api_key：优先使用用户传入，其次使用服务端环境变量中的默认 key
    user_key = (data.get("api_key") or "").strip()
    server_key = ""
    if configured["id"] == "deepseek":
        server_key = app_config.DEEPSEEK_API_KEY
    # openai_compatible / clarity_gateway 等没有服务端 key
    api_key = user_key or server_key
    if configured.get("requires_api_key") and not api_key:
        raise ValueError(f"服务商 {configured['name']} 需要 API Key，请在设置面板填写")
    result["api_key"] = api_key
    return result


def _collect_user_context():
    """收集用户上下文（收藏、偏好）。"""
    try:
        saved_titles = [r["movie_title"] for r in user_service.get_watchlist()[:20]]
        prefs = user_service.get_preferences()
    except Exception:
        logger.exception("收集用户上下文失败")
        saved_titles = []
        prefs = {}
    return saved_titles, prefs


@bp.route("/api/recommend", methods=["POST"])
def api_recommend():
    """AI 个性化推荐 — SSE 流式输出。"""
    if not _ai_available():
        return jsonify(
            {"error": "未配置 AI，请在设置中开启或配置 AI 服务商"}
        ), 500

    data = request.get_json(silent=True) or {}
    try:
        provider = _provider_from_request(data)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400

    saved_titles, prefs = _collect_user_context()
    movies = movie_service.load_movies()
    prompt = ai_service.build_recommend_prompt(movies, saved_titles, prefs, data.get("extra", ""))

    try:
        return Response(
            stream_with_context(ai_service.stream_recommend(prompt, provider)),
            mimetype="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )
    except Exception as e:
        return _handle_ai_error(e, "AI 推荐")


@bp.route("/api/smart-recommend", methods=["POST"])
def api_smart_recommend():
    """基于自然语言模糊描述的 RAG 推荐 — SSE 流式输出。"""
    if not _ai_available():
        return jsonify(
            {"error": "未配置 AI，请在设置中开启或配置 AI 服务商"}
        ), 500

    data = request.get_json(silent=True) or {}
    try:
        provider = _provider_from_request(data)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400

    query = (data.get("query", "") or "").strip()
    top_k = min(int(data.get("top_k", 5)), 8)
    if not query:
        return jsonify({"error": "query 不能为空"}), 400

    try:
        # 先由 LLM 把模糊查询扩展成多个检索词，再分别检索合并
        expanded_queries = expand_query(query, provider)
        candidates = ai_service.rag_engine.search_movies_multi(
            expanded_queries, top_k=30, min_score=0.0
        )
    except Exception as e:
        logger.exception("检索失败")
        return jsonify({"error": f"检索失败: {e}"}), 500

    if not candidates:
        return (
            jsonify(
                {
                    "error": "未找到相关电影，请换种描述试试",
                    "can_search_online": True,
                    "suggested_title": query,
                }
            ),
            404,
        )

    # 如果最相关的候选也低于阈值，直接告知用户未找到直接匹配，避免 LLM 编造
    if candidates[0]["_score"] < SMART_RECOMMEND_MIN_SCORE:
        return (
            jsonify(
                {
                    "error": "片库中未找到直接匹配的电影，请尝试输入更具体的片名、演员或导演。",
                    "can_search_online": True,
                    "suggested_title": query,
                }
            ),
            404,
        )

    profile = user_service.get_user_profile()
    prompt = ai_service.build_smart_recommend_prompt(query, candidates, top_k, profile)

    try:
        return Response(
            stream_with_context(ai_service.stream_smart_recommend(prompt, provider)),
            mimetype="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )
    except Exception as e:
        return _handle_ai_error(e, "RAG 推荐")


@bp.route("/api/ai-briefing", methods=["POST"])
def api_ai_briefing():
    """AI 影评简报 — SSE 流式输出。"""
    if not _ai_available():
        return jsonify(
            {"error": "未配置 AI，请在设置中开启或配置 AI 服务商"}
        ), 500

    data = request.get_json(silent=True) or {}
    try:
        provider = _provider_from_request(data)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400

    prompt = ai_service.build_briefing_prompt(100)

    try:
        return Response(
            stream_with_context(ai_service.stream_briefing(prompt, provider)),
            mimetype="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )
    except Exception as e:
        return _handle_ai_error(e, "AI 影评简报")


@bp.route("/api/dashboard-insight", methods=["POST"])
def api_dashboard_insight():
    """数据大屏 AI 解读 — 基于当前筛选数据流式生成洞察。"""
    if not _ai_available():
        return jsonify(
            {"error": "未配置 AI，请在设置中开启或配置 AI 服务商"}
        ), 500

    data = request.get_json(silent=True) or {}
    try:
        provider = _provider_from_request(data)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400

    year_min = data.get("year_min")
    year_max = data.get("year_max")
    genre = (data.get("genre") or "").strip()

    # 统一用过滤后的聚合数据，保证 AI 解读与大屏图表口径一致
    dashboard_data = movie_service.get_dashboard_data(
        year_min=int(year_min) if year_min is not None else None,
        year_max=int(year_max) if year_max is not None else None,
        genre=genre,
        apply_family_mode=False,
    )
    prompt = ai_service.build_dashboard_insight_prompt(dashboard_data)

    try:
        return Response(
            stream_with_context(ai_service.stream_briefing(prompt, provider)),
            mimetype="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )
    except Exception as e:
        return _handle_ai_error(e, "AI 大屏解读")


@bp.route("/api/movie-insight", methods=["POST"])
def api_movie_insight():
    """AI 单部影片深度洞察 — SSE 流式输出。"""
    if not _ai_available():
        return jsonify(
            {"error": "未配置 AI，请在设置中开启或配置 AI 服务商"}
        ), 500

    data = request.get_json(silent=True) or {}
    try:
        provider = _provider_from_request(data)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400

    movie_id = data.get("id")
    title = data.get("title")

    if movie_id is None and not title:
        return jsonify({"error": "请提供 id 或 title 参数"}), 400

    movies = movie_service.load_movies()
    movie = ai_service.find_movie_by_id_or_title(movies, movie_id=movie_id, title=title)
    if movie is None:
        return jsonify({"error": "未找到指定电影"}), 404

    prompt = ai_service.build_movie_insight_prompt(movie, movies)

    try:
        return Response(
            stream_with_context(ai_service.stream_movie_insight(prompt, provider)),
            mimetype="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )
    except Exception as e:
        return _handle_ai_error(e, "AI 影片洞察")


@bp.route("/api/ai/providers", methods=["GET"])
def api_ai_providers():
    """返回可用的 AI 服务商列表（不含敏感凭据）。"""
    providers = [
        {
            "id": p["id"],
            "name": p["name"],
            "enabled": p.get("enabled", False),
            "requires_api_key": p.get("requires_api_key", False),
            "base_url": p.get("base_url", ""),
            "model": p.get("model", ""),
        }
        for p in app_config.AI_PROVIDERS
    ]
    return jsonify({
        "providers": providers,
        "default_provider": app_config.AI_PROVIDER,
        "ai_mode": app_config.AI_MODE,
    })


@bp.route("/api/ai/models", methods=["GET"])
def api_ai_models():
    """按 provider 拉取远端可用模型列表（带服务端缓存）。"""
    if app_config.AI_MODE == "mock":
        return jsonify({"models": ["mock"]})

    provider_id = (request.args.get("provider") or app_config.AI_PROVIDER or "deepseek").strip()
    configured = next(
        (p for p in app_config.AI_PROVIDERS if p["id"] == provider_id and p.get("enabled")),
        None,
    )
    if configured is None:
        return jsonify({"error": f"AI 服务商 {provider_id} 未启用"}), 400

    # 构造调用 /models 所需的最小 provider 配置
    base_url = (request.args.get("base_url") or configured.get("base_url", "")).strip()
    model = (request.args.get("model") or configured.get("model", "")).strip()
    user_key = (request.args.get("api_key") or "").strip()
    server_key = app_config.DEEPSEEK_API_KEY if configured["id"] == "deepseek" else ""
    api_key = user_key or server_key or "no-key"

    if configured.get("requires_api_key") and not (user_key or server_key):
        return jsonify({"error": "该服务商需要 API Key"}), 400

    cache_key = f"ai_models:{provider_id}:{base_url or 'default'}"
    cached = cache_service.cache_get(cache_key, ttl=300)

    try:
        from web.services.ai.core import _http_client

        url = _models_url(base_url)
        resp = _http_client().get(
            url,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=10,
        )
        if not resp.ok:
            # 远端失败时，若有缓存则返回缓存（降级），否则报错
            if cached and isinstance(cached, dict) and cached.get("models"):
                return jsonify(cached)
            return jsonify({"error": f"拉取模型列表失败: {resp.status_code}"}), 502
        data = resp.json()
        models = [m.get("id") or m.get("model") for m in data.get("data", []) if m]
        # 部分网关不返回 /models，兜底返回默认模型
        if not models and model:
            models = [model]
        result = {"models": models, "default": model}
        cache_service.cache_set(cache_key, result)
        return jsonify(result)
    except Exception as e:
        logger.exception("拉取模型列表失败")
        if cached and isinstance(cached, dict) and cached.get("models"):
            return jsonify(cached)
        return jsonify({"error": f"拉取模型列表失败: {e}"}), 502
