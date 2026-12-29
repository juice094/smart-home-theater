"""
电影数据洞察、统计摘要与数据大屏聚合指标。
"""

import csv
from collections import Counter
from pathlib import Path

from core import config as app_config
from web.services import cache as cache_service
from web.services.movies.filter import _movie_countries, _movie_genres, filter_movies
from web.services.movies.loader import load_movies
from web.services.user import movie_passes_family_mode


def get_summary_stats(movies: list[dict]) -> dict:
    """返回首页统计摘要。"""
    ratings = [float(m["评分"]) for m in movies if m.get("评分")]
    avg_rating = round(sum(ratings) / len(ratings), 2) if ratings else 0

    countries: set[str] = set()
    genres: set[str] = set()
    for m in movies:
        countries.update(_movie_countries(m))
        genres.update(_movie_genres(m))

    return {
        "total_movies": len(movies),
        "avg_rating": avg_rating,
        "country_count": len(countries),
        "genre_count": len(genres),
    }


def get_movie_insights(movies: list[dict], movie_id: int) -> dict | None:
    """返回单部电影的数据洞察，带缓存。"""
    if movie_id < 0 or movie_id >= len(movies):
        return None
    target = movies[movie_id]
    if not movie_passes_family_mode(target):
        return None

    cache_key = f"movie_insights:{movie_id}"
    cached = cache_service.cache_get(cache_key, app_config.MOVIE_INSIGHTS_CACHE_TTL)
    if cached is not None:
        return cached

    ratings = [float(x.get("评分", 0) or 0) for x in movies]
    target_rating = float(target.get("评分", 0) or 0)

    below = sum(1 for r in ratings if r < target_rating)
    percentile = round(below / len(ratings) * 100, 1) if ratings else 0

    primary_genre = (target.get("类型") or "").split("/")[0].strip()
    genre_movies = [x for x in movies if primary_genre and primary_genre in (x.get("类型") or "")]
    genre_movies.sort(key=lambda x: float(x.get("评分", 0) or 0), reverse=True)
    genre_rank = next(
        (i + 1 for i, x in enumerate(genre_movies) if x.get("_id") == target.get("_id")),
        None,
    )
    genre_total = len(genre_movies)

    year = str(target.get("年份", "") or "").strip()
    year_movies = [x for x in movies if str(x.get("年份", "") or "").strip() == year]
    year_avg = (
        round(sum(float(x.get("评分", 0) or 0) for x in year_movies) / len(year_movies), 2)
        if year_movies
        else 0
    )

    primary_country = (target.get("制片国家") or "").split("/")[0].strip()
    country_movies = [
        x for x in movies if primary_country and primary_country in (x.get("制片国家") or "")
    ]
    country_avg = (
        round(sum(float(x.get("评分", 0) or 0) for x in country_movies) / len(country_movies), 2)
        if country_movies
        else 0
    )

    director = (target.get("导演") or "").split("/")[0].strip()
    director_movies = [x for x in movies if director and director in (x.get("导演") or "")]
    director_movies.sort(key=lambda x: float(x.get("评分", 0) or 0), reverse=True)

    similar = []
    for x in movies:
        if x.get("_id") == target.get("_id"):
            continue
        if primary_genre and primary_genre in (x.get("类型") or ""):
            r = float(x.get("评分", 0) or 0)
            if abs(r - target_rating) <= 0.5:
                similar.append(x)
    similar.sort(key=lambda x: float(x.get("评分", 0) or 0), reverse=True)

    def mini(m: dict) -> dict:
        return {
            "_id": m.get("_id"),
            "片名": m.get("片名"),
            "评分": m.get("评分"),
            "年份": m.get("年份"),
            "封面URL": m.get("封面URL"),
        }

    result = {
        "movie_id": movie_id,
        "rating": target_rating,
        "percentile": percentile,
        "primary_genre": primary_genre,
        "genre_rank": genre_rank,
        "genre_total": genre_total,
        "year": year,
        "year_avg": year_avg,
        "year_count": len(year_movies),
        "primary_country": primary_country,
        "country_avg": country_avg,
        "country_count": len(country_movies),
        "director": director,
        "director_movies": [mini(x) for x in director_movies[:10]],
        "similar_movies": [mini(x) for x in similar[:12]],
        "all_avg": round(sum(ratings) / len(ratings), 2) if ratings else 0,
        "all_count": len(movies),
    }
    cache_service.cache_set(cache_key, result)
    return result


def _avg(values: list[float]) -> float:
    """计算平均分，保留两位小数。"""
    return round(sum(values) / len(values), 2) if values else 0.0


def _safe_int(value, default=0):
    """安全地把字符串/数字转为 int。"""
    try:
        return int(float(value))
    except (ValueError, TypeError):
        return default


def _to_sorted_list(counter, exclude=None):
    """把 Counter 转为按值降序的 {name, value} 列表。"""
    exclude = exclude or set()
    return [
        {"name": k, "value": v}
        for k, v in sorted(counter.items(), key=lambda x: -x[1])
        if k not in exclude
    ]


def _valid_actor_name(name: str) -> bool:
    """过滤演员字段中的占位符与无意义条目。"""
    if not name or len(name) < 2:
        return False
    return name not in {"...", "..", ".", "?", "??", "未知", "佚名"}


def _load_wordcloud(limit: int = 80) -> list[dict]:
    """加载 analyzer 输出的词云数据。"""
    wordcloud = []
    wordcloud_path = Path(app_config.WEB_DATA_DIR) / "wordcloud.csv"
    try:
        with open(wordcloud_path, encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            for row in reader:
                wordcloud.append(
                    {"name": row.get("关键词", ""), "value": int(row.get("频率", 0) or 0)}
                )
    except FileNotFoundError:
        pass
    return wordcloud[:limit]


def build_dashboard_summary(movies: list[dict]) -> dict:
    """从电影列表构建数据大屏聚合指标（不缓存、不加载 CSV）。

    该函数可被 AI prompt 构建器复用，保证大屏与 AI 简报/推荐的口径一致。
    """
    ratings = [float(m.get("评分", 0) or 0) for m in movies if float(m.get("评分", 0) or 0) > 0]

    country_cnt = Counter()
    genre_cnt = Counter()
    year_cnt = Counter()
    decade_cnt = Counter()
    duration_groups = Counter()

    for m in movies:
        for c in (m.get("制片国家", "") or "").split("/"):
            if c.strip():
                country_cnt[c.strip()] += 1
        for g in (m.get("类型", "") or "").split("/"):
            if g.strip():
                genre_cnt[g.strip()] += 1
        y = m.get("年份", "")
        if y and y.isdigit():
            yi = int(y)
            if yi >= 1900:
                year_cnt[y] += 1
                decade = f"{yi // 10 * 10}s"
                decade_cnt[decade] += 1
        duration = m.get("片长", "")
        if duration and "分钟" in duration:
            try:
                minutes = int(duration.replace("分钟", "").strip())
                if minutes < 90:
                    duration_groups["<90分钟"] += 1
                elif minutes < 120:
                    duration_groups["90-120分钟"] += 1
                elif minutes < 150:
                    duration_groups["120-150分钟"] += 1
                else:
                    duration_groups[">150分钟"] += 1
            except ValueError:
                pass

    # 导演/演员统计
    director_cnt = Counter()
    actor_cnt = Counter()
    director_rating: dict[str, list[float]] = {}
    actor_rating: dict[str, list[float]] = {}
    for m in movies:
        r = float(m.get("评分", 0) or 0)
        for d in (m.get("导演", "") or "").split("/"):
            d = d.strip()
            if d:
                director_cnt[d] += 1
                director_rating.setdefault(d, []).append(r)
        for a in (m.get("主演", "") or "").split("/"):
            a = a.strip()
            if _valid_actor_name(a):
                actor_cnt[a] += 1
                actor_rating.setdefault(a, []).append(r)

    # 类型/国家均分
    genre_rating: dict[str, list[float]] = {}
    country_rating: dict[str, list[float]] = {}
    for m in movies:
        r = float(m.get("评分", 0) or 0)
        if r <= 0:
            continue
        for g in (m.get("类型", "") or "").split("/"):
            if g.strip():
                genre_rating.setdefault(g.strip(), []).append(r)
        for c in (m.get("制片国家", "") or "").split("/"):
            if c.strip():
                country_rating.setdefault(c.strip(), []).append(r)

    # 年度均分
    year_rating: dict[str, list[float]] = {}
    for m in movies:
        r = float(m.get("评分", 0) or 0)
        y = m.get("年份", "")
        if r > 0 and y and y.isdigit() and int(y) >= 1900:
            year_rating.setdefault(y, []).append(r)

    # 评分分布：固定区间，便于跨筛选条件对比
    rating_distribution = _to_sorted_list(
        Counter(
            {
                "9.5+": sum(1 for r in ratings if r >= 9.5),
                "9.0-9.5": sum(1 for r in ratings if 9.0 <= r < 9.5),
                "8.5-9.0": sum(1 for r in ratings if 8.5 <= r < 9.0),
                "8.0-8.5": sum(1 for r in ratings if 8.0 <= r < 8.5),
                "<8.0": sum(1 for r in ratings if r < 8.0),
            }
        )
    )

    # TOP 榜单
    sorted_movies = sorted(
        [m for m in movies if float(m.get("评分", 0) or 0) > 0],
        key=lambda m: (float(m.get("评分", 0) or 0), _safe_int(m.get("评分人数", 0))),
        reverse=True,
    )
    top_rated = [
        {
            "id": m.get("_id"),
            "title": m.get("片名", ""),
            "rating": float(m.get("评分", 0) or 0),
            "year": m.get("年份", ""),
            "director": m.get("导演", ""),
            "genres": m.get("类型", ""),
        }
        for m in sorted_movies[:10]
    ]

    # 各类型 TOP 10（用于数据大屏分页标签）
    top_rated_by_genre: dict[str, list[dict]] = {}
    top_genres = [g[0] for g in genre_cnt.most_common(15)]
    for g in top_genres:
        genre_movies = [
            m
            for m in movies
            if g in {x.strip() for x in (m.get("类型", "") or "").split("/") if x.strip()}
            and float(m.get("评分", 0) or 0) > 0
        ]
        sorted_genre = sorted(
            genre_movies,
            key=lambda m: (float(m.get("评分", 0) or 0), _safe_int(m.get("评分人数", 0))),
            reverse=True,
        )
        top_rated_by_genre[g] = [
            {"id": m.get("_id"), "title": m.get("片名", ""), "rating": float(m.get("评分", 0) or 0)}
            for m in sorted_genre[:10]
        ]

    # ponytail: 均分 TOP 统一门槛为作品数≥3，避免导演/演员口径不一致。
    min_avg_samples = 3

    return {
        "total_movies": len(movies),
        "avg_rating": round(sum(ratings) / len(ratings), 2) if ratings else 0,
        "high_rated_count": sum(1 for r in ratings if r >= 8.5),
        "total_countries": len(country_cnt),
        "total_directors": len(director_cnt),
        "total_actors": len(actor_cnt),
        "rating_distribution": rating_distribution,
        "genre_counts": [{"name": k, "count": v} for k, v in genre_cnt.most_common(15)],
        "genre_rating": [
            {"name": k, "avg": _avg(v), "count": len(v)}
            for k, v in sorted(genre_rating.items(), key=lambda x: -_avg(x[1]))
            if len(v) >= min_avg_samples
        ],
        "country_counts": [{"name": k, "count": v} for k, v in country_cnt.most_common(10)],
        "country_rating": [
            {"name": k, "avg": _avg(v), "count": len(v)}
            for k, v in sorted(country_rating.items(), key=lambda x: -_avg(x[1]))
            if len(v) >= min_avg_samples
        ],
        "year_distribution": sorted(
            ({"name": y, "count": c} for y, c in year_cnt.items()),
            key=lambda x: int(x["name"]),
        ),
        "year_rating": sorted(
            (
                {"name": y, "avg": _avg(v), "count": len(v)}
                for y, v in year_rating.items()
                if len(v) >= 1
            ),
            key=lambda x: int(x["name"]),
        ),
        "decade_distribution": _to_sorted_list(decade_cnt),
        "duration_distribution": _to_sorted_list(duration_groups),
        "director_counts": [{"name": k, "count": v} for k, v in director_cnt.most_common(10)],
        "director_rating": [
            {"name": k, "avg": _avg(v), "count": len(v)}
            for k, v in sorted(director_rating.items(), key=lambda x: -_avg(x[1]))
            if len(v) >= min_avg_samples
        ],
        "actor_counts": [{"name": k, "count": v} for k, v in actor_cnt.most_common(10)],
        "actor_rating": [
            {"name": k, "avg": _avg(v), "count": len(v)}
            for k, v in sorted(actor_rating.items(), key=lambda x: -_avg(x[1]))
            if len(v) >= min_avg_samples
        ],
        "top_rated": top_rated,
        "top_rated_by_genre": top_rated_by_genre,
    }


def get_dashboard_data(
    year_min: int | None = None,
    year_max: int | None = None,
    genre: str = "",
    apply_family_mode: bool = False,
) -> dict:
    """返回数据大屏聚合指标，支持按年份/类型过滤，带缓存。"""
    cache_key = f"dashboard_data:{year_min or ''}:{year_max or ''}:{genre or ''}:{apply_family_mode}"
    cached = cache_service.cache_get(cache_key, app_config.DASHBOARD_CACHE_TTL)
    if cached is not None:
        return cached

    movies = load_movies()
    filtered = filter_movies(
        movies,
        genre=genre,
        year_min=year_min,
        year_max=year_max,
        apply_family_mode=apply_family_mode,
    )

    result = build_dashboard_summary(filtered)
    # 前端新 dashboard 与 AI 解读均不再使用以下字段，剔除以减少传输体积
    for key in (
        "genre_rating",
        "country_rating",
        "director_rating",
        "actor_rating",
        "decade_distribution",
        "duration_distribution",
        "wordcloud",
    ):
        result.pop(key, None)
    cache_service.cache_set(cache_key, result)
    return result
