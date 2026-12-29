"""
pipelines/movie/analyzer/dimensions.py 单元测试
"""

import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT))

import pandas as pd
import pytest

from pipelines.movie.analyzer.dimensions import (
    _analyze_country_distribution,
    _analyze_director_stats,
    _analyze_duration_distribution,
    _analyze_genre_distribution,
    _analyze_language_distribution,
    _analyze_movie_lists,
    _analyze_rating_vs_comments,
    _analyze_score_distribution,
    _analyze_wordcloud,
    _analyze_year_trend,
    analyze,
)


@pytest.fixture
def sample_df():
    return pd.DataFrame(
        {
            "片名": ["电影A", "电影B", "电影C"],
            "评分": [8.5, 9.0, 8.0],
            "评分人数": ["1000人评价", "2000人评价", "500人评价"],
            "评分人数_clean": [1000, 2000, 500],
            "评论数": [100, 200, 50],
            "评论数_clean": [100, 200, 50],
            "导演": ["导演A", "导演B", "导演A / 导演C"],
            "导演_list": [["导演A"], ["导演B"], ["导演A", "导演C"]],
            "主演": ["演员A", "演员B", "演员C"],
            "类型": ["剧情", "剧情 / 犯罪", "喜剧"],
            "制片国家": ["美国", "美国 / 英国", "中国"],
            "语言": ["英语", "英语 / 汉语", "汉语"],
            "片长": ["120分钟", "90分钟", "100分钟"],
            "片长_min": [120, 90, 100],
            "上映日期": ["1994-01-01", "1999-01-01", "2000-01-01"],
            "年份": ["1994", "1999", "2000"],
            "年份_clean": [1994, 1999, 2000],
            "原名": ["Title A", "Title B", "Title C"],
            "又名": ["Aka A", "Aka B", "Aka C"],
            "短评": ["很好", "不错", "一般"],
            "简介": ["简介A", "简介B", "简介C"],
            "封面URL": ["urlA", "urlB", "urlC"],
            "详情URL": ["detailA", "detailB", "detailC"],
            "标签": ["", "", ""],
        }
    )


class TestAnalyze:
    def test_keys_and_types(self, sample_df):
        results = analyze(sample_df)
        expected_dfs = {
            "score_distribution",
            "director_stats",
            "country_distribution",
            "genre_distribution",
            "year_trend",
            "rating_vs_comments",
            "duration_distribution",
            "language_distribution",
            "wordcloud",
            "movies_top100",
            "movies_full",
            "movies_complete",
            "movies_deep_complete",
        }
        for key in expected_dfs:
            assert key in results
            assert isinstance(results[key], pd.DataFrame)
        assert isinstance(results["_missing_report"], dict)


class TestScoreDistribution:
    def test_columns(self, sample_df):
        df = _analyze_score_distribution(sample_df)
        assert list(df.columns) == ["评分区间", "数量"]
        assert df["数量"].sum() == len(sample_df)


class TestDirectorStats:
    def test_basic(self, sample_df):
        df = _analyze_director_stats(sample_df)
        assert list(df.columns) == ["导演", "作品数", "平均评分"]
        # 导演A 出现 2 次
        director_a = df[df["导演"] == "导演A"].iloc[0]
        assert director_a["作品数"] == 2


class TestCountryDistribution:
    def test_basic(self, sample_df):
        df = _analyze_country_distribution(sample_df)
        assert list(df.columns) == ["国家", "数量"]
        assert df["数量"].sum() == 4  # 美国 x2, 英国 x1, 中国 x1


class TestGenreDistribution:
    def test_basic(self, sample_df):
        df = _analyze_genre_distribution(sample_df)
        assert list(df.columns) == ["类型", "数量", "平均评分"]
        drama = df[df["类型"] == "剧情"].iloc[0]
        assert drama["数量"] == 2


class TestYearTrend:
    def test_basic(self, sample_df):
        df = _analyze_year_trend(sample_df)
        assert list(df.columns) == ["年份", "数量", "平均评分"]
        assert len(df) == 3


class TestRatingVsComments:
    def test_basic(self, sample_df):
        df = _analyze_rating_vs_comments(sample_df)
        assert list(df.columns) == ["片名", "评分", "评论数"]
        assert len(df) == 3


class TestDurationDistribution:
    def test_basic(self, sample_df):
        df = _analyze_duration_distribution(sample_df)
        assert list(df.columns) == ["片名", "片长", "评分"]
        assert len(df) == 3


class TestLanguageDistribution:
    def test_basic(self, sample_df):
        df = _analyze_language_distribution(sample_df)
        assert list(df.columns) == ["语言", "数量"]
        assert df["数量"].sum() == 4


class TestWordcloud:
    def test_basic(self, sample_df):
        df = _analyze_wordcloud(sample_df)
        assert list(df.columns) == ["关键词", "频率"]
        # 停用词应被过滤
        assert "一个" not in df["关键词"].values


class TestMovieLists:
    def test_columns_and_completeness(self, sample_df):
        clean, report = _analyze_movie_lists(sample_df)
        assert "核心完整" in clean.columns
        assert "深度完整" in clean.columns
        assert report["total_movies"] == 3
        assert report["core_complete"] == 3
        assert report["deep_complete"] == 3
        assert "missing_field_counts" in report
