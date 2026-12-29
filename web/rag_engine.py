"""
RAG 模糊找片引擎
================
基于本地 TF-IDF 索引做初筛，再交给 LLM 做语义精排和推荐理由生成。
"""

import pickle
import re

import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity

try:
    from core import config as app_config
except ImportError:
    import config as app_config

DATA_DIR = app_config.WEB_DATA_DIR
INDEX_PATH = DATA_DIR / "tfidf_index.pkl"
MOVIES_PATH = DATA_DIR / "movies_complete.csv"

# 模块级缓存，避免每次搜索都从磁盘读取
_index_cache = None
_movies_cache = None


def _tfidf_tokenizer(text: str) -> list[str]:
    """简单分词：中文 2-4 字滑动窗口 + 2 个及以上连续字母/数字。

    ponytail: 不使用 jieba，用滑动窗口兼顾「诺兰的电影」这类自然语言查询
    与「千与千寻」这类专有名词，避免整句被当成一个不可匹配的 token。
    """
    tokens: list[str] = []
    # 中文：2-4 字滑动窗口，覆盖查询中的局部匹配
    for match in re.finditer(r"[一-鿿]+", text):
        chars = match.group(0)
        max_n = min(4, len(chars))
        for n in range(2, max_n + 1):
            for i in range(len(chars) - n + 1):
                tokens.append(chars[i : i + n])
    # 英文/数字：保留 2 字符以上片段
    tokens.extend(re.findall(r"[A-Za-z0-9]{2,}", text))
    return tokens


def _load_index():
    """加载 TF-IDF 索引（模块级缓存，避免重复磁盘 I/O）。"""
    global _index_cache
    if _index_cache is not None:
        return _index_cache
    if not INDEX_PATH.exists():
        raise FileNotFoundError(
            f"TF-IDF 索引不存在: {INDEX_PATH}，请先运行 pipelines/movie/analyzer/analyze.py"
        )
    with open(INDEX_PATH, "rb") as f:
        _index_cache = pickle.load(f)
    return _index_cache


def _load_movies() -> pd.DataFrame:
    """加载电影完整数据（模块级缓存）。"""
    global _movies_cache
    if _movies_cache is not None:
        return _movies_cache
    if not MOVIES_PATH.exists():
        raise FileNotFoundError(f"电影数据不存在: {MOVIES_PATH}")
    df = pd.read_csv(MOVIES_PATH, encoding="utf-8-sig")
    df = df.fillna("")
    _movies_cache = df
    return df


def build_movie_text(m: pd.Series) -> str:
    """组合电影检索文本。"""
    parts = [
        str(m.get("片名", "")),
        str(m.get("原名", "")),
        str(m.get("又名", "")),
        str(m.get("类型", "")),
        str(m.get("导演", "")),
        str(m.get("主演", "")),
        str(m.get("制片国家", "")),
        str(m.get("语言", "")),
        str(m.get("年份", "")),
        str(m.get("简介", "")),
        str(m.get("短评", "")),
    ]
    return " ".join(p for p in parts if p and p != "nan")


def search_movies(query: str, top_k: int = 30) -> list[dict]:
    """用 TF-IDF 余弦相似度检索相关电影。"""
    return search_movies_multi([query], top_k=top_k)


def search_movies_multi(queries: list[str], top_k: int = 30, min_score: float = 0.0) -> list[dict]:
    """用多个查询词分别检索，合并去重并按最高得分排序。

    - queries: 查询词列表（通常来自 LLM query expansion）
    - top_k: 返回结果上限
    - min_score: 最低相似度阈值，低于该值的单条结果会被过滤
    """
    if not queries:
        return []

    index = _load_index()
    movies = _load_movies()

    vectorizer = index["vectorizer"]
    matrix = index["matrix"]
    movie_ids = index["movie_ids"]

    best_scores: dict[int, float] = {}
    for query in queries:
        if not query or not query.strip():
            continue
        query_vec = vectorizer.transform([query])
        scores = cosine_similarity(query_vec, matrix).flatten()
        for movie_id, score in zip(movie_ids, scores, strict=False):
            if score < min_score:
                continue
            best_scores[movie_id] = max(best_scores.get(movie_id, 0.0), float(score))

    sorted_ids = sorted(best_scores.items(), key=lambda x: x[1], reverse=True)[:top_k]
    results = []
    for movie_id, score in sorted_ids:
        m = movies.iloc[movie_id]
        results.append(
            {
                "_id": int(movie_id),
                "_score": score,
                **m.to_dict(),
            }
        )
    return results


def format_candidates(candidates: list[dict]) -> str:
    """把候选电影格式化为 LLM 可读的文本。"""
    lines = []
    for i, m in enumerate(candidates, 1):
        lines.append(
            f"{i}. 《{m['片名']}》 评分{m.get('评分', '?')}/10 | "
            f"类型:{m.get('类型', '?')} | 国家:{m.get('制片国家', '?')} | "
            f"年份:{m.get('年份', '?')} | 导演:{m.get('导演', '?')} | "
            f"主演:{m.get('主演', '?')[:60]} | "
            f"简介:{(m.get('简介', '') or m.get('短评', ''))[:120]}"
        )
    return "\n".join(lines)


def clear_cache() -> None:
    """清除模块级缓存（分析流程重建索引后调用）。"""
    global _index_cache, _movies_cache
    _index_cache = None
    _movies_cache = None
