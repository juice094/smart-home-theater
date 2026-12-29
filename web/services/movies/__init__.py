"""
电影数据服务包：加载、过滤、洞察。

保持向后兼容：
    import web.services.movies as movie_service
    movie_service.load_movies()
"""

from web.services.movies.filter import (
    filter_movies,
    get_movie_by_id,
    paginate,
    random_movies,
    search_movies,
    sort_movies,
)
from web.services.movies.insights import (
    build_dashboard_summary,
    get_dashboard_data,
    get_movie_insights,
    get_summary_stats,
)
from web.services.movies.loader import clear_movies_cache, load_csv, load_movies

__all__ = [
    "load_csv",
    "load_movies",
    "clear_movies_cache",
    "filter_movies",
    "sort_movies",
    "paginate",
    "search_movies",
    "random_movies",
    "get_movie_by_id",
    "get_summary_stats",
    "get_movie_insights",
    "build_dashboard_summary",
    "get_dashboard_data",
]
