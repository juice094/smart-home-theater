"""
web/services/movies/insights.py 单元测试
"""

import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT))

import pytest

from web.services.movies.insights import (
    _avg,
    _safe_int,
    _to_sorted_list,
    _valid_actor_name,
    build_dashboard_summary,
    get_dashboard_data,
    get_movie_insights,
    get_summary_stats,
)


@pytest.fixture
def sample_movies():
    return [
        {
            "_id": 0,
            "片名": "电影A",
            "评分": "8.5",
            "年份": "1994",
            "类型": "剧情 / 犯罪",
            "制片国家": "美国",
            "导演": "导演A",
            "主演": "演员A / 演员B",
            "片长": "120分钟",
            "评分人数": "1000",
            "封面URL": "urlA",
        },
        {
            "_id": 1,
            "片名": "电影B",
            "评分": "9.0",
            "年份": "1994",
            "类型": "剧情",
            "制片国家": "美国",
            "导演": "导演B",
            "主演": "演员C",
            "片长": "90分钟",
            "评分人数": "2000",
            "封面URL": "urlB",
        },
        {
            "_id": 2,
            "片名": "电影C",
            "评分": "8.0",
            "年份": "2000",
            "类型": "喜剧",
            "制片国家": "中国",
            "导演": "导演C",
            "主演": "演员D",
            "片长": "100分钟",
            "评分人数": "500",
            "封面URL": "urlC",
        },
    ]


class TestSummaryStats:
    def test_basic(self, sample_movies):
        stats = get_summary_stats(sample_movies)
        assert stats["total_movies"] == 3
        assert stats["avg_rating"] == 8.5
        assert stats["country_count"] == 2
        assert stats["genre_count"] == 3

    def test_empty(self):
        stats = get_summary_stats([])
        assert stats == {"total_movies": 0, "avg_rating": 0, "country_count": 0, "genre_count": 0}


class TestMovieInsights:
    def test_basic(self, sample_movies):
        insights = get_movie_insights(sample_movies, 0)
        assert insights is not None
        assert insights["movie_id"] == 0
        assert insights["rating"] == 8.5
        assert insights["primary_genre"] == "剧情"
        assert insights["year"] == "1994"
        assert "director_movies" in insights
        assert "similar_movies" in insights

    def test_out_of_range(self, sample_movies):
        assert get_movie_insights(sample_movies, -1) is None
        assert get_movie_insights(sample_movies, 100) is None

    def test_cache_hit(self, sample_movies, monkeypatch):
        called = []

        def fake_cache_get(key, ttl):
            if not called:
                called.append(1)
                return None
            return {"cached": True}

        def fake_cache_set(key, value):
            pass

        import web.services.movies.insights as insights_module

        monkeypatch.setattr(insights_module.cache_service, "cache_get", fake_cache_get)
        monkeypatch.setattr(insights_module.cache_service, "cache_set", fake_cache_set)

        first = get_movie_insights(sample_movies, 0)
        assert "movie_id" in first
        second = get_movie_insights(sample_movies, 0)
        assert second == {"cached": True}


class TestHelpers:
    def test_avg(self):
        assert _avg([1.0, 2.0, 3.0]) == 2.0
        assert _avg([]) == 0.0

    def test_safe_int(self):
        assert _safe_int("10") == 10
        assert _safe_int("10.5") == 10
        assert _safe_int("abc") == 0
        assert _safe_int(None, default=-1) == -1

    def test_to_sorted_list(self):
        counter = Counter({"a": 3, "b": 1, "c": 5})
        result = _to_sorted_list(counter)
        assert [item["name"] for item in result] == ["c", "a", "b"]
        assert result[0] == {"name": "c", "value": 5}

    def test_to_sorted_list_with_exclude(self):
        counter = Counter({"a": 3, "b": 1})
        result = _to_sorted_list(counter, exclude={"b"})
        assert [item["name"] for item in result] == ["a"]

    def test_valid_actor_name(self):
        assert _valid_actor_name("演员A") is True
        assert _valid_actor_name("...") is False
        assert _valid_actor_name("") is False
        assert _valid_actor_name("a") is False


class TestDashboardSummary:
    def test_structure(self, sample_movies):
        summary = build_dashboard_summary(sample_movies)
        assert summary["total_movies"] == 3
        assert "avg_rating" in summary
        assert "genre_counts" in summary
        assert "country_counts" in summary
        assert "top_rated" in summary
        assert isinstance(summary["top_rated"], list)
        assert summary["top_rated"][0]["title"] == "电影B"  # 评分最高

    def test_duration_groups(self, sample_movies):
        summary = build_dashboard_summary(sample_movies)
        assert "duration_distribution" in summary
        names = {item["name"] for item in summary["duration_distribution"]}
        assert names.issubset({"<90分钟", "90-120分钟", "120-150分钟", ">150分钟"})


class TestDashboardData:
    def test_filter_and_strip_fields(self, sample_movies, monkeypatch):
        monkeypatch.setattr(
            "web.services.movies.insights.load_movies",
            lambda refresh=False: sample_movies,
        )
        data = get_dashboard_data(genre="剧情")
        assert data["total_movies"] == 2
        assert "genre_rating" not in data
        assert "country_rating" not in data
        assert "director_rating" not in data
        assert "actor_rating" not in data
        assert "decade_distribution" not in data
        assert "duration_distribution" not in data
        assert "wordcloud" not in data
