"""
电影列表过滤、排序、分页、搜索与随机推荐。
"""

import random
import re

from core import config as app_config
from web.services.user import movie_passes_family_mode


def _movie_genres(m: dict) -> set[str]:
    return {g.strip() for g in (m.get("类型", "") or "").split("/") if g.strip()}


def _movie_countries(m: dict) -> set[str]:
    return {c.strip() for c in (m.get("制片国家", "") or "").split("/") if c.strip()}


def _is_truthy(v) -> bool:
    """CSV 布尔字段兼容 true/1/yes（忽略大小写）。"""
    if v is None:
        return False
    return str(v).strip().lower() in {"true", "1", "yes"}


def filter_movies(
    movies: list[dict],
    *,
    genre: str = "",
    country: str = "",
    year_min: int | None = None,
    year_max: int | None = None,
    rating_min: float | None = None,
    rating_max: float | None = None,
    search: str = "",
    apply_family_mode: bool = True,
    core_complete_only: bool = False,
    deep_complete_only: bool = False,
) -> list[dict]:
    """按多种条件过滤电影列表。"""
    wanted_genres = {g.strip() for g in genre.split(",") if g.strip()} if genre else set()
    wanted_countries = {c.strip() for c in country.split(",") if c.strip()} if country else set()
    search_lower = search.lower() if search else ""

    filtered = []
    for m in movies:
        if apply_family_mode and not movie_passes_family_mode(m):
            continue

        if wanted_genres and not (wanted_genres & _movie_genres(m)):
            continue

        if wanted_countries and not (wanted_countries & _movie_countries(m)):
            continue

        year_val = int(m.get("年份", 0) or 0)
        if year_min is not None and year_val < year_min:
            continue
        if year_max is not None and year_val > year_max:
            continue

        rating_val = float(m.get("评分", 0) or 0)
        if rating_min is not None and rating_val < rating_min:
            continue
        if rating_max is not None and rating_val > rating_max:
            continue

        if search_lower:
            fields = " ".join(
                [
                    m.get("片名", ""),
                    m.get("导演", ""),
                    m.get("主演", ""),
                    m.get("简介", ""),
                    m.get("类型", ""),
                    m.get("制片国家", ""),
                ]
            ).lower()
            if search_lower not in fields:
                continue

        if core_complete_only and not _is_truthy(m.get("核心完整")):
            continue
        if deep_complete_only and not _is_truthy(m.get("深度完整")):
            continue

        filtered.append(m)

    return filtered


def sort_movies(movies: list[dict], sort_by: str, order: str) -> list[dict]:
    """对电影列表排序。"""

    def _sort_key(m: dict):
        if sort_by == "rating":
            return float(m.get("评分", 0) or 0)
        if sort_by == "year":
            return int(m.get("年份", 0) or 0)
        if sort_by == "title":
            return m.get("片名", "")
        return float(m.get("评分", 0) or 0)

    movies.sort(key=_sort_key, reverse=(order == "desc"))
    return movies


def paginate(movies: list[dict], page: int, per_page: int) -> tuple[list[dict], int]:
    """对电影列表分页。返回 (当前页数据, 总数)。"""
    per_page = min(per_page, app_config.MAX_PER_PAGE)
    total = len(movies)
    start = (page - 1) * per_page
    end = start + per_page
    return movies[start:end], total


# 简单中文停用词表，减少长句搜索时的噪声匹配
_SEARCH_STOP_WORDS = set(
    "的是我的你他她它我们和与或在有被把给都让看想要会能都也就很非常电影影片部个"
    "一些找推荐适合类似像有没有场一不了吗呢吧啊哦嗯这那之"
    "人自由于电影想看"
    "可以来去过着到才再又还也只最更太比较怎样样么什谁哪几多"
    "少没下库应该必须需要"
)


def _add_token(tokens: list[str], token: str) -> None:
    """去重添加 token。"""
    if token and token not in tokens:
        tokens.append(token)


def _search_tokens(query: str) -> list[str]:
    """把查询拆成搜索 token。

    - 英文/空格分隔文本按空格分；
    - 短中文词组（≤6 字且无空格）整体保留，保证精确匹配；
    - 长中文句子按停用词和标点切分为实词片段，并对较长片段生成前 2-4 字前缀，
      避免自然语言中连写的多个关键词被整体匹配。
    """
    tokens: list[str] = []
    for raw in query.lower().split():
        if not re.search(r"[\u4e00-\u9fff]", raw):
            _add_token(tokens, raw)
            continue
        chars = list(raw)
        if len(chars) <= 6:
            if raw not in _SEARCH_STOP_WORDS:
                _add_token(tokens, raw)
            continue
        # 长句：按停用词和标点切分为实词片段
        current: list[str] = []
        for c in chars:
            if c in _SEARCH_STOP_WORDS or not re.match(r"[\u4e00-\u9fffA-Za-z0-9]", c):
                if len(current) >= 2:
                    part = "".join(current)
                    _add_token(tokens, part)
                    # 对较长片段生成前 2-4 字前缀，提升片名等短关键词匹配机会
                    for n in range(2, min(4, len(part)) + 1):
                        _add_token(tokens, part[:n])
                current = []
            else:
                current.append(c)
        if len(current) >= 2:
            part = "".join(current)
            _add_token(tokens, part)
            for n in range(2, min(4, len(part)) + 1):
                _add_token(tokens, part[:n])
    return tokens


def search_movies(movies: list[dict], query: str) -> list[dict]:
    """全文搜索（片名/导演/演员/简介/类型/国家/原名）。

    片名匹配权重为 3，导演/主演/类型权重为 2，简介/国家/原名权重为 1，
    让精确片名搜索时相关影片排在前面。
    """
    if not query:
        return []

    tokens = _search_tokens(query)
    results = []
    for i, m in enumerate(movies):
        if not movie_passes_family_mode(m):
            continue

        title = str(m.get("片名", "")).lower()
        director = str(m.get("导演", "")).lower()
        cast = str(m.get("主演", "")).lower()
        genres = str(m.get("类型", "")).lower()
        overview = str(m.get("简介", "")).lower()
        country = str(m.get("制片国家", "")).lower()
        original = str(m.get("原名", "")).lower()

        score = 0
        for t in tokens:
            if t in title:
                score += 3
            elif t in director or t in cast or t in genres:
                score += 2
            elif t in overview or t in country or t in original:
                score += 1

        if score > 0:
            m_copy = dict(m)
            m_copy["_id"] = i
            m_copy["_score"] = score
            results.append(m_copy)

    results.sort(key=lambda m: m["_score"], reverse=True)
    return results[:30]


def random_movies(
    movies: list[dict],
    *,
    count: int = 6,
    genre: str = "",
    rating_min: float | None = None,
) -> tuple[list[dict], int]:
    """批量随机推荐电影。返回 (选中电影, 可用池大小)。"""
    count = max(1, min(count, app_config.MAX_RANDOM_BATCH))

    pool = movies[:]
    if genre:
        wanted = {g.strip() for g in genre.split(",")}
        pool = [m for m in pool if wanted & _movie_genres(m)]
    if rating_min is not None:
        pool = [m for m in pool if float(m.get("评分", 0) or 0) >= rating_min]

    pool = [m for m in pool if movie_passes_family_mode(m)]

    if not pool:
        return [], 0

    n = min(count, len(pool))
    picked = random.sample(pool, n)
    for m in picked:
        m["_id"] = movies.index(m)
    return picked, len(pool)


def get_movie_by_id(movies: list[dict], movie_id: int) -> dict | None:
    """按 ID 获取电影，若越界或在家庭模式下隐藏则返回 None。"""
    if movie_id < 0 or movie_id >= len(movies):
        return None
    m = movies[movie_id]
    if not movie_passes_family_mode(m):
        return None
    return m
