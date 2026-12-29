"""
pipelines/movie/analyzer/indexer.py 单元测试
"""

import pickle
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT))

import pandas as pd
import pytest

from pipelines.movie.analyzer.indexer import _build_text, build_tfidf_index


@pytest.fixture
def sample_df():
    return pd.DataFrame(
        {
            "片名": ["电影A", "电影B"],
            "原名": ["Title A", "Title B"],
            "又名": ["Aka A", "Aka B"],
            "类型": ["剧情", "喜剧"],
            "标签": ["", ""],
            "导演": ["导演A", "导演B"],
            "主演": ["演员A", "演员B"],
            "制片国家": ["美国", "中国"],
            "语言": ["英语", "汉语"],
            "年份": ["1994", "2000"],
            "简介": ["简介A", "简介B"],
            "短评": ["短评A", "短评B"],
        }
    )


class TestBuildText:
    def test_title_repeated(self, sample_df):
        text = _build_text(sample_df.iloc[0])
        assert text.count("电影A") == 2
        assert "导演A" in text
        assert "演员A" in text

    def test_skips_nan(self):
        row = pd.Series({"片名": "电影", "导演": "导演", "主演": float("nan")})
        text = _build_text(row)
        assert "电影" in text
        assert "导演" in text
        assert "nan" not in text


class TestBuildTfidfIndex:
    def test_creates_pickle(self, sample_df, tmp_path, monkeypatch):
        monkeypatch.setattr("pipelines.movie.analyzer.indexer.OUT_DIR", tmp_path)
        build_tfidf_index(sample_df)

        index_path = tmp_path / "tfidf_index.pkl"
        assert index_path.exists()

        with open(index_path, "rb") as f:
            index = pickle.load(f)
        assert "vectorizer" in index
        assert "matrix" in index
        assert "movie_ids" in index
        assert len(index["movie_ids"]) == 2
