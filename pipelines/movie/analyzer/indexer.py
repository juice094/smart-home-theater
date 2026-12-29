"""
TF-IDF 检索索引构建。
"""

import pickle

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer

from core import config as app_config
from web.rag_engine import _tfidf_tokenizer

OUT_DIR = app_config.WEB_DATA_DIR


def _build_text(row: pd.Series) -> str:
    title = str(row.get("片名", ""))
    original = str(row.get("原名", ""))
    alias = str(row.get("又名", ""))
    # 片名重复 2 次提升权重，既让短词组片名（如"指环王"）进入特征表，
    # 又不至于过度稀释导演/主演/类型等字段的权重。
    parts = [
        title,
        title,
        original,
        alias,
        str(row.get("类型", "")),
        str(row.get("标签", "")),
        str(row.get("导演", "")),
        str(row.get("主演", "")),
        str(row.get("制片国家", "")),
        str(row.get("语言", "")),
        str(row.get("年份", "")),
        str(row.get("简介", "")),
        str(row.get("短评", "")),
    ]
    return " ".join(p for p in parts if p and p != "nan")


def build_tfidf_index(movies_df: pd.DataFrame) -> None:
    """为电影构建 TF-IDF 检索索引并持久化。"""
    # 重置索引，使索引与 movies_complete.csv 的行号一一对应
    movies_df = movies_df.reset_index(drop=True)

    texts = movies_df.apply(_build_text, axis=1).tolist()
    vectorizer = TfidfVectorizer(
        tokenizer=_tfidf_tokenizer,
        lowercase=False,
        max_features=5000,
    )
    matrix = vectorizer.fit_transform(texts)

    index_path = OUT_DIR / "tfidf_index.pkl"
    with open(index_path, "wb") as f:
        pickle.dump(
            {
                "vectorizer": vectorizer,
                "matrix": matrix,
                # 使用位置索引，保证 rag_engine 用 iloc 读取时不越界
                "movie_ids": list(range(len(movies_df))),
            },
            f,
        )
    print(f"  ✅ TF-IDF 索引: {index_path} ({matrix.shape})")
