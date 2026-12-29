"""
web/services/movies.py 单元测试
"""

import pytest

from web.services import movies as movie_service


@pytest.fixture(autouse=True)
def clear_cache(client):
    """autouse fixture 借用 client 的应用上下文并清理缓存。"""
    movie_service.clear_movies_cache()
    yield
    movie_service.clear_movies_cache()


@pytest.fixture
def sample_movies():
    return [
        {
            "_id": 0,
            "片名": "肖申克的救赎",
            "评分": "9.7",
            "年份": "1994",
            "类型": "剧情/犯罪",
            "制片国家": "美国",
            "导演": "弗兰克·德拉邦特",
            "主演": "蒂姆·罗宾斯/摩根·弗里曼",
            "简介": "希望让人自由",
        },
        {
            "_id": 1,
            "片名": "霸王别姬",
            "评分": "9.6",
            "年份": "1993",
            "类型": "剧情/爱情/同性",
            "制片国家": "中国/香港",
            "导演": "陈凯歌",
            "主演": "张国荣/张丰毅",
            "简介": "风华绝代",
        },
        {
            "_id": 2,
            "片名": "千与千寻",
            "评分": "9.4",
            "年份": "2001",
            "类型": "动画/奇幻/冒险",
            "制片国家": "日本",
            "导演": "宫崎骏",
            "主演": "柊瑠美/入野自由",
            "简介": "迷失与成长",
        },
    ]


def test_filter_movies_by_genre(sample_movies):
    result = movie_service.filter_movies(sample_movies, genre="剧情", apply_family_mode=False)
    assert len(result) == 2
    assert result[0]["片名"] == "肖申克的救赎"
    assert result[1]["片名"] == "霸王别姬"


def test_filter_movies_by_country(sample_movies):
    result = movie_service.filter_movies(sample_movies, country="日本", apply_family_mode=False)
    assert len(result) == 1
    assert result[0]["片名"] == "千与千寻"


def test_filter_movies_by_year_range(sample_movies):
    result = movie_service.filter_movies(
        sample_movies, year_min=1994, year_max=2001, apply_family_mode=False
    )
    assert len(result) == 2


def test_filter_movies_by_rating_range(sample_movies):
    result = movie_service.filter_movies(sample_movies, rating_min=9.5, apply_family_mode=False)
    assert len(result) == 2


def test_filter_movies_by_search(sample_movies):
    result = movie_service.filter_movies(sample_movies, search="宫崎骏", apply_family_mode=False)
    assert len(result) == 1
    assert result[0]["片名"] == "千与千寻"


def test_sort_movies_by_rating(sample_movies):
    sorted_movies = movie_service.sort_movies(sample_movies[:], "rating", "desc")
    assert sorted_movies[0]["片名"] == "肖申克的救赎"


def test_sort_movies_by_year(sample_movies):
    sorted_movies = movie_service.sort_movies(sample_movies[:], "year", "asc")
    assert sorted_movies[0]["片名"] == "霸王别姬"


def test_paginate(sample_movies):
    page_data, total = movie_service.paginate(sample_movies, page=1, per_page=2)
    assert total == 3
    assert len(page_data) == 2


def test_search_movies(sample_movies):
    results = movie_service.search_movies(sample_movies, "让人自由")
    assert len(results) == 1
    assert results[0]["片名"] == "肖申克的救赎"


def test_filter_movies_by_completeness(sample_movies):
    sample_movies[0]["核心完整"] = "True"
    sample_movies[1]["核心完整"] = "False"
    sample_movies[2]["深度完整"] = "True"
    result = movie_service.filter_movies(sample_movies, core_complete_only=True, apply_family_mode=False)
    assert len(result) == 1
    assert result[0]["片名"] == "肖申克的救赎"
    result = movie_service.filter_movies(sample_movies, deep_complete_only=True, apply_family_mode=False)
    assert len(result) == 1
    assert result[0]["片名"] == "千与千寻"


def test_random_movies(sample_movies):
    picked, total = movie_service.random_movies(sample_movies, count=2)
    assert total == 3
    assert len(picked) == 2


def test_get_movie_by_id(sample_movies):
    m = movie_service.get_movie_by_id(sample_movies, 1)
    assert m is not None
    assert m["片名"] == "霸王别姬"


def test_get_movie_by_id_out_of_range(sample_movies):
    assert movie_service.get_movie_by_id(sample_movies, 100) is None


def test_get_summary_stats(sample_movies):
    stats = movie_service.get_summary_stats(sample_movies)
    assert stats["total_movies"] == 3
    assert stats["avg_rating"] == 9.57


def test_get_movie_insights(sample_movies):
    insights = movie_service.get_movie_insights(sample_movies, 0)
    assert insights is not None
    assert insights["movie_id"] == 0
    assert insights["percentile"] == 66.7


def test_build_dashboard_summary(sample_movies):
    summary = movie_service.build_dashboard_summary(sample_movies)
    assert summary["total_movies"] == 3
    assert "avg_rating" in summary
    assert "genre_counts" in summary
    assert "country_counts" in summary
    assert "top_rated" in summary
    assert len(summary["top_rated"]) == 3
    # TOP 榜单应包含扩展字段
    first = summary["top_rated"][0]
    assert "year" in first
    assert "director" in first
    assert "genres" in first


def test_get_dashboard_data_with_filters():
    # 使用完整 CSV 验证过滤后总数减少
    data = movie_service.get_dashboard_data(
        year_min=1994, year_max=2001, genre="剧情", apply_family_mode=False
    )
    assert "total_movies" in data
    assert "top_rated_by_genre" in data
    assert data["total_movies"] >= 0
    # 过滤后年份分布应在范围内
    for y in data["year_distribution"]:
        assert 1994 <= int(y["name"]) <= 2001


def test_dashboard_avg_thresholds_unified(sample_movies):
    summary = movie_service.build_dashboard_summary(sample_movies)
    for key in ["genre_rating", "country_rating", "director_rating", "actor_rating"]:
        for item in summary[key]:
            assert item["count"] >= 3, f"{key} 门槛应统一为≥3，实际 {item['count']}"
