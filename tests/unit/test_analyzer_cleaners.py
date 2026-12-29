"""
pipelines/movie/analyzer/cleaners.py 单元测试
"""

import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT))

from pipelines.movie.analyzer.cleaners import _parse_duration, _split_slash, load_and_clean


class TestParseDuration:
    def test_minutes_suffix(self):
        assert _parse_duration("120分钟") == 120

    def test_minutes_with_space(self):
        assert _parse_duration("120 分钟") == 120

    def test_digits_only(self):
        assert _parse_duration("90") == 90

    def test_empty(self):
        assert _parse_duration("") == 0
        assert _parse_duration(None) == 0

    def test_no_digits(self):
        assert _parse_duration("未知") == 0


class TestSplitSlash:
    def test_basic(self):
        assert _split_slash("a / b / c") == ["a", "b", "c"]

    def test_empty(self):
        assert _split_slash("") == []
        assert _split_slash(None) == []

    def test_whitespace_trimmed(self):
        assert _split_slash("  a  /  b  ") == ["a", "b"]


class TestLoadAndClean:
    def test_load_and_clean(self, tmp_path, monkeypatch):
        csv_path = tmp_path / "movies_enriched.csv"
        csv_path.write_text(
            "片名,评分,评分人数,导演,主演,类型,制片国家,语言,片长,上映日期,年份,原名,又名,短评,简介,评论数,封面URL,详情URL\n"
            "电影A,8.5,1000人评价,导演A,演员A,剧情,中国,汉语,100分钟,2020-01-01,2020,Title,Aka,短评,简介,100,url,detail\n"
            "电影B,0,2000人评价,导演B,演员B,喜剧,美国,英语,110分钟,2021-01-01,2021,Title2,Aka2,短评,简介,200,url2,detail2\n",
            encoding="utf-8-sig",
        )
        monkeypatch.setattr("pipelines.movie.analyzer.cleaners.RAW_CSV", csv_path)

        df = load_and_clean()
        assert len(df) == 1
        assert df.iloc[0]["片名"] == "电影A"
        assert df.iloc[0]["评分"] == 8.5
        assert df.iloc[0]["评分人数_clean"] == 1000
        assert df.iloc[0]["评论数_clean"] == 100
        assert df.iloc[0]["年份_clean"] == 2020
        assert df.iloc[0]["片长_min"] == 100
        assert df.iloc[0]["导演_list"] == ["导演A"]

    def test_old_csv_without_tag(self, tmp_path, monkeypatch):
        csv_path = tmp_path / "movies_enriched.csv"
        csv_path.write_text(
            "片名,评分,评分人数,导演,主演,类型,制片国家,语言,片长,上映日期,年份,原名,又名,短评,简介,评论数,封面URL,详情URL\n"
            "电影A,8.5,1000人评价,导演A,演员A,剧情,中国,汉语,100分钟,2020-01-01,2020,Title,Aka,短评,简介,100,url,detail\n",
            encoding="utf-8-sig",
        )
        monkeypatch.setattr("pipelines.movie.analyzer.cleaners.RAW_CSV", csv_path)

        df = load_and_clean()
        assert "标签" in df.columns
        assert df.iloc[0]["标签"] == ""
