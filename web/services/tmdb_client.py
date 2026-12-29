"""TMDB API 客户端封装。

提供电影搜索和详情获取，支持代理与 SSL 跳过（走代理时）。
被 web/services/search_and_add.py 和 pipelines/movie/crawler/tmdb_fetch.py 共用。
"""

import os
from typing import Any

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

TMDB_BASE = "https://api.themoviedb.org/3"
TMDB_IMAGE = "https://image.tmdb.org/t/p/w500"

# TMDB genre → 中文映射
GENRE_MAP = {
    "Action": "动作",
    "Adventure": "冒险",
    "Animation": "动画",
    "Comedy": "喜剧",
    "Crime": "犯罪",
    "Documentary": "纪录",
    "Drama": "剧情",
    "Family": "家庭",
    "Fantasy": "奇幻",
    "History": "历史",
    "Horror": "恐怖",
    "Music": "音乐",
    "Mystery": "悬疑",
    "Romance": "爱情",
    "Science Fiction": "科幻",
    "TV Movie": "电视电影",
    "Thriller": "惊悚",
    "War": "战争",
    "Western": "西部",
}

HEADERS = {"User-Agent": "ezclass/1.0", "Accept": "application/json"}


def _http_proxy() -> str:
    return os.environ.get("HTTP_PROXY", "")


def _session(proxy: str | None = None) -> requests.Session:
    """返回配置好代理/SSL 的 session。

    Args:
        proxy: 显式传入的代理地址；为空则读取 HTTP_PROXY 环境变量。
    """
    session = requests.Session()
    proxy = (proxy or "").strip() or _http_proxy()
    if proxy:
        session.proxies = {"http": proxy, "https": proxy}
        session.verify = False
    return session


def search_movie(title: str, api_key: str, year: str | None = None, proxy: str | None = None) -> dict[str, Any] | None:
    """在 TMDB 搜索电影，返回最佳匹配结果（含 id）。

    Args:
        title: 片名（中文或英文）
        api_key: TMDB API Key
        year: 年份（可选）
        proxy: 代理地址（可选）

    Returns:
        TMDB search result dict，未找到返回 None
    """
    if not title or not api_key:
        return None

    params = {"api_key": api_key, "query": title, "language": "zh-CN", "page": 1}
    if year and str(year).isdigit():
        params["year"] = year

    try:
        resp = _session(proxy).get(
            f"{TMDB_BASE}/search/movie", params=params, headers=HEADERS, timeout=15
        )
        if resp.status_code == 200:
            results = resp.json().get("results", [])
            if results:
                return results[0]
    except Exception:
        pass
    return None


def get_movie_detail(tmdb_id: int | str, api_key: str, proxy: str | None = None) -> dict[str, Any] | None:
    """获取 TMDB 电影详情（中文），并转换为项目标准字段。

    Args:
        tmdb_id: TMDB 电影 ID
        api_key: TMDB API Key
        proxy: 代理地址（可选）

    Returns:
        标准字段 dict，失败返回 None
    """
    if not tmdb_id or not api_key:
        return None

    params = {"api_key": api_key, "language": "zh-CN", "append_to_response": "credits"}
    try:
        resp = _session(proxy).get(
            f"{TMDB_BASE}/movie/{tmdb_id}", params=params, headers=HEADERS, timeout=15
        )
        if resp.status_code != 200:
            return None
        d = resp.json()

        # 英文名兜底
        en_params = {"api_key": api_key, "language": "en-US"}
        en_resp = _session(proxy).get(
            f"{TMDB_BASE}/movie/{tmdb_id}", params=en_params, headers=HEADERS, timeout=15
        )
        en_d = en_resp.json() if en_resp.status_code == 200 else {}

        directors = " / ".join(
            c["name"]
            for c in d.get("credits", {}).get("crew", [])
            if c.get("job") == "Director"
        )
        casts = " / ".join(
            c["name"] for c in d.get("credits", {}).get("cast", [])[:10]
        )
        genres = " / ".join(
            GENRE_MAP.get(g["name"], g["name"]) for g in d.get("genres", [])
        )
        countries = " / ".join(
            c.get("name", "") for c in d.get("production_countries", [])
        )
        languages = " / ".join(
            lang.get("name", lang.get("english_name", ""))
            for lang in d.get("spoken_languages", [])
        )
        duration = d.get("runtime", 0)
        pubdate = d.get("release_date", "")
        year = pubdate[:4] if pubdate else ""
        original_title = d.get("original_title", "")
        overview = d.get("overview", "")[:500]
        poster = f"{TMDB_IMAGE}{d['poster_path']}" if d.get("poster_path") else ""
        vote_avg = d.get("vote_average", 0)
        vote_count = d.get("vote_count", 0)
        title_cn = d.get("title", "")

        # 构建标准字段
        return {
            "片名": title_cn,
            "评分": str(round(vote_avg, 1)),
            "评分人数": str(vote_count),
            "导演": directors,
            "主演": casts,
            "类型": genres,
            "制片国家": countries,
            "语言": languages,
            "片长": f"{duration}分钟" if duration else "",
            "上映日期": pubdate,
            "年份": year,
            "原名": original_title,
            "又名": en_d.get("title", original_title)
            if en_d.get("title", original_title) != original_title
            else original_title,
            "短评": "",
            "简介": overview,
            "评论数": "",
            "封面URL": poster,
            "详情URL": f"https://www.themoviedb.org/movie/{tmdb_id}",
        }
    except Exception:
        return None



