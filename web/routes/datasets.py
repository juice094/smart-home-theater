"""
通用分析数据集与聚合指标路由。
"""

from flask import Blueprint, jsonify, make_response, request

from core import config as app_config
from web.services import movies as movie_service

bp = Blueprint("api_datasets", __name__)


@bp.route("/api/<dataset>")
def api_dataset(dataset: str):
    """通用分析数据集返回。"""
    if dataset not in app_config.DATASETS:
        return jsonify({"error": "未知数据集"}), 404
    data = movie_service.load_csv(dataset)
    return jsonify(data)


@bp.route("/api/summary")
def api_summary():
    movies = movie_service.load_movies(refresh=request.args.get("refresh", "") == "1")
    resp = make_response(jsonify(movie_service.get_summary_stats(movies)))
    resp.headers["Cache-Control"] = f"public, max-age={app_config.API_CACHE_MAX_AGE}"
    return resp


@bp.route("/api/dashboard-data")
def api_dashboard_data():
    """返回用于数据大屏的聚合指标，支持按年份/类型过滤。"""
    try:
        year_min = request.args.get("year_min", type=int)
        year_max = request.args.get("year_max", type=int)
        genre = request.args.get("genre", "").strip()
        data = movie_service.get_dashboard_data(
            year_min=year_min,
            year_max=year_max,
            genre=genre,
            apply_family_mode=False,
        )
        resp = make_response(jsonify(data))
        resp.headers["Cache-Control"] = f"public, max-age={app_config.API_CACHE_MAX_AGE}"
        return resp
    except Exception as e:
        import traceback

        traceback.print_exc()
        return jsonify({"error": str(e)}), 500
