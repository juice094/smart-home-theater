"""
电影相关 REST API 路由。
"""

from flask import Blueprint, jsonify, request

from core import config as app_config
from web.services import movies as movie_service

bp = Blueprint("api_movies", __name__)


@bp.route("/api/movies")
def api_movies():
    """电影列表 — 支持过滤、排序、分页。"""
    movies = movie_service.load_movies(refresh=request.args.get("refresh", "") == "1")

    filtered = movie_service.filter_movies(
        movies,
        genre=request.args.get("genre", "").strip(),
        country=request.args.get("country", "").strip(),
        year_min=request.args.get("year_min", type=int),
        year_max=request.args.get("year_max", type=int),
        rating_min=request.args.get("rating_min", type=float),
        rating_max=request.args.get("rating_max", type=float),
        search=request.args.get("search", "").strip(),
        core_complete_only=request.args.get("core_complete", "").strip().lower()
        in {"1", "true", "yes"},
        deep_complete_only=request.args.get("deep_complete", "").strip().lower()
        in {"1", "true", "yes"},
    )

    movie_service.sort_movies(
        filtered,
        sort_by=request.args.get("sort_by", "评分"),
        order=request.args.get("order", "desc"),
    )

    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", app_config.DEFAULT_PER_PAGE, type=int)
    page_data, total = movie_service.paginate(filtered, page, per_page)

    return jsonify(
        {
            "data": page_data,
            "total": total,
            "page": page,
            "per_page": per_page,
            "total_pages": max(1, (total + per_page - 1) // per_page),
        }
    )


@bp.route("/api/movies/<int:movie_id>")
def api_movie_detail(movie_id: int):
    """单部电影详情。"""
    movies = movie_service.load_movies(refresh=request.args.get("refresh", "") == "1")
    m = movie_service.get_movie_by_id(movies, movie_id)
    if m is None:
        return jsonify({"error": "电影不存在或已在家庭模式下隐藏"}), 404
    return jsonify(m)


@bp.route("/api/movies/<int:movie_id>/insights")
def api_movie_insights(movie_id: int):
    """单部电影数据洞察。"""
    movies = movie_service.load_movies(refresh=request.args.get("refresh", "") == "1")
    insights = movie_service.get_movie_insights(movies, movie_id)
    if insights is None:
        return jsonify({"error": "电影不存在或已在家庭模式下隐藏"}), 404
    return jsonify(insights)


@bp.route("/api/movies/random")
def api_random_movie():
    """随机推荐一部电影。"""
    movies = movie_service.load_movies()
    picked, _ = movie_service.random_movies(movies, count=1)
    if not picked:
        return jsonify({"error": "暂无可推荐电影"}), 404
    return jsonify(picked[0])


@bp.route("/api/movies/random/batch")
def api_random_movie_batch():
    """批量随机推荐电影（去重）。"""
    movies = movie_service.load_movies()
    count = request.args.get("count", 6, type=int)
    genre = request.args.get("genre", "").strip()
    rating_min = request.args.get("rating_min", type=float)
    picked, pool_size = movie_service.random_movies(
        movies,
        count=count,
        genre=genre,
        rating_min=rating_min,
    )
    return jsonify({"data": picked, "pool_size": pool_size})


@bp.route("/api/movies/titles")
def api_movie_titles():
    """返回所有电影片名与 id 对照表，用于前端自动补全。"""
    movies = movie_service.load_movies()
    return jsonify(
        [
            {"id": m.get("_id"), "title": m.get("片名", ""), "rating": m.get("评分", "")}
            for m in movies
        ]
    )


@bp.route("/api/search")
def api_search():
    """全文搜索接口。"""
    query = request.args.get("q", "").strip()
    if not query:
        return jsonify({"results": []})
    movies = movie_service.load_movies()
    results = movie_service.search_movies(movies, query)
    return jsonify({"results": results})
