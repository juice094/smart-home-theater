"""
web/services/movies/loader.py 单元测试
"""

import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT))

import pytest

from web.services.movies import loader as loader_module
from web.services.movies.loader import _canonical_key, clear_movies_cache, load_csv, load_movies


@pytest.fixture(autouse=True)
def reset_cache():
    """每个用例前清除模块级缓存，避免相互影响。"""
    clear_movies_cache()
    yield
    clear_movies_cache()


class TestLoadCsv:
    def test_load_existing_csv(self, tmp_path, monkeypatch):
        monkeypatch.setattr("core.config.WEB_DATA_DIR", tmp_path)
        csv_path = tmp_path / "test_dataset.csv"
        csv_path.write_text("a,b\n1,2\n3,4", encoding="utf-8-sig")
        rows = load_csv("test_dataset")
        assert rows == [{"a": "1", "b": "2"}, {"a": "3", "b": "4"}]

    def test_load_missing_csv_returns_empty(self, tmp_path, monkeypatch):
        monkeypatch.setattr("core.config.WEB_DATA_DIR", tmp_path)
        assert load_csv("not_exist") == []


class TestCanonicalKey:
    def test_basic_key(self):
        m = {"片名": "肖申克的救赎", "年份": "1994", "导演": "弗兰克·德拉邦特"}
        assert _canonical_key(m) == "肖申克的救赎|1994|弗兰克·德拉邦特"

    def test_multiple_directors_use_first(self):
        m = {"片名": "电影", "年份": "2000", "导演": "导演A / 导演B"}
        # 导演字段保留中文字符，去除拉丁字母编号
        assert _canonical_key(m) == "电影|2000|导演"

    def test_year_extracts_four_digits(self):
        m = {"片名": "电影", "年份": "2020-01-01", "导演": "导演"}
        assert _canonical_key(m) == "电影|2020|导演"

    def test_title_pipe_replaced(self):
        m = {"片名": "A|B", "年份": "2000", "导演": "导演"}
        assert _canonical_key(m) == "A B|2000|导演"


class TestLoadMovies:
    def test_load_and_cache(self, tmp_path, monkeypatch):
        monkeypatch.setattr("core.config.WEB_DATA_DIR", tmp_path)
        csv_path = tmp_path / "movies_complete.csv"
        csv_path.write_text(
            "片名,评分,导演,主演,类型,制片国家,语言,片长,上映日期,年份,原名,又名,短评,简介,评论数,封面URL,详情URL,标签\n"
            "电影A,8.5,导演A,演员A,剧情,中国,汉语,100分钟,2020-01-01,2020,Title,Aka,,简介,100,url,detail,\n",
            encoding="utf-8-sig",
        )

        movies = load_movies()
        assert len(movies) == 1
        assert movies[0]["_id"] == 0
        assert movies[0]["片名"] == "电影A"

        # 第二次调用应走缓存
        assert loader_module._movies_cache is not None
        assert load_movies() is movies

    def test_refresh_reloads(self, tmp_path, monkeypatch):
        monkeypatch.setattr("core.config.WEB_DATA_DIR", tmp_path)
        csv_path = tmp_path / "movies_complete.csv"
        csv_path.write_text(
            "片名,评分,导演,主演,类型,制片国家,语言,片长,上映日期,年份,原名,又名,短评,简介,评论数,封面URL,详情URL,标签\n"
            "电影A,8.5,导演A,演员A,剧情,中国,汉语,100分钟,2020-01-01,2020,Title,Aka,,简介,100,url,detail,\n",
            encoding="utf-8-sig",
        )

        first = load_movies()
        # 修改文件内容
        csv_path.write_text(
            "片名,评分,导演,主演,类型,制片国家,语言,片长,上映日期,年份,原名,又名,短评,简介,评论数,封面URL,详情URL,标签\n"
            "电影B,9.0,导演B,演员B,喜剧,美国,英语,110分钟,2021-01-01,2021,Title2,Aka2,,简介,200,url2,detail2,\n",
            encoding="utf-8-sig",
        )
        second = load_movies(refresh=True)
        assert second[0]["片名"] == "电影B"
        assert second is not first

    def test_deduplication_by_canonical_key(self, tmp_path, monkeypatch):
        monkeypatch.setattr("core.config.WEB_DATA_DIR", tmp_path)
        csv_path = tmp_path / "movies_complete.csv"
        csv_path.write_text(
            "片名,评分,导演,主演,类型,制片国家,语言,片长,上映日期,年份,原名,又名,短评,简介,评论数,封面URL,详情URL,标签\n"
            "电影A,8.5,导演A,演员A,剧情,中国,汉语,100分钟,2020-01-01,2020,Title,Aka,,简介,100,url,detail,\n"
            "电影A,8.6,导演A,演员A,剧情,中国,汉语,100分钟,2020-01-01,2020,Title,Aka,,简介,100,url,detail,\n",
            encoding="utf-8-sig",
        )
        movies = load_movies()
        assert len(movies) == 1
        assert movies[0]["评分"] == "8.5"  # 保留首次出现

    def test_fallback_to_movies_full(self, tmp_path, monkeypatch):
        monkeypatch.setattr("core.config.WEB_DATA_DIR", tmp_path)
        full_path = tmp_path / "movies_full.csv"
        full_path.write_text(
            "片名,评分,导演,主演,类型,制片国家,语言,片长,上映日期,年份,原名,又名,短评,简介,评论数,封面URL,详情URL,标签\n"
            "电影A,8.5,导演A,演员A,剧情,中国,汉语,100分钟,2020-01-01,2020,Title,Aka,,简介,100,url,detail,\n",
            encoding="utf-8-sig",
        )
        movies = load_movies()
        assert len(movies) == 1


class TestClearMoviesCache:
    def test_clear_cache(self, tmp_path, monkeypatch):
        monkeypatch.setattr("core.config.WEB_DATA_DIR", tmp_path)
        csv_path = tmp_path / "movies_complete.csv"
        csv_path.write_text(
            "片名,评分,导演,主演,类型,制片国家,语言,片长,上映日期,年份,原名,又名,短评,简介,评论数,封面URL,详情URL,标签\n"
            "电影A,8.5,导演A,演员A,剧情,中国,汉语,100分钟,2020-01-01,2020,Title,Aka,,简介,100,url,detail,\n",
            encoding="utf-8-sig",
        )
        load_movies()
        assert loader_module._movies_cache is not None
        clear_movies_cache()
        assert loader_module._movies_cache is None
        assert loader_module._movies_cache_time == 0.0
