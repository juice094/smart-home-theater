"""TMDB 电影详情获取器。替代豆瓣 API，免费稳定。

使用前需要 TMDB API Key（免费注册：https://www.themoviedb.org/settings/api）:
  - 在 .env 中设置 TMDB_API_KEY=your_key
  - 或运行时传入: python pipelines/movie/crawler/tmdb_fetch.py 300 your_tmdb_key

输出:
  data/raw/movie/movies_tmdb.csv  -- 与 movies_enriched.csv 同构的 19 列数据
                                   （含自动生成的"标签"列）

用法:
  python pipelines/movie/crawler/tmdb_fetch.py              # 默认取前 300 个 discovered_ids
  python pipelines/movie/crawler/tmdb_fetch.py 500          # 取前 500 个
  python pipelines/movie/crawler/tmdb_fetch.py 500 YOUR_KEY # 临时指定 key
"""

import argparse
import csv
import json
import os
import sys
import time
from pathlib import Path

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# 加载项目根目录的 .env
PROJ = Path(__file__).parent.parent.parent.parent
_ENV = PROJ / ".env"
if _ENV.exists():
    try:
        from dotenv import load_dotenv
        load_dotenv(_ENV)
    except ImportError:
        # ponytail: 若未安装 python-dotenv，则手工解析最小 .env
        with open(_ENV, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip())

sys.path.insert(0, str(PROJ))
from core import config as app_config
from core.utils import auto_tag

RAW_DIR = app_config.RAW_MOVIE_DIR
IDS_FILE = RAW_DIR / "discovered_ids.json"
OUT_FILE = RAW_DIR / "movies_tmdb.csv"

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

_http_proxy = os.environ.get("HTTP_PROXY", "")
PROXIES = {"http": _http_proxy, "https": _http_proxy} if _http_proxy else None
VERIFY = not bool(_http_proxy)  # 走代理时跳过 SSL 验证

COLUMNS = [
    "片名",
    "评分",
    "评分人数",
    "导演",
    "主演",
    "类型",
    "制片国家",
    "语言",
    "片长",
    "上映日期",
    "年份",
    "原名",
    "又名",
    "短评",
    "简介",
    "评论数",
    "封面URL",
    "详情URL",
    "标签",
]


def _get(url, **kw):
    """统一请求封装，代理模式跳过 SSL 验证。"""
    return requests.get(
        url, headers=HEADERS, timeout=15, proxies=PROXIES, verify=VERIFY, **kw
    )


def search_tmdb(title: str, api_key: str, year: str | None = None) -> int | None:
    """在 TMDB 搜索中文片名匹配的电影，返回首个结果的 id。"""
    params = {"api_key": api_key, "query": title, "language": "zh-CN", "page": 1}
    if year and year.isdigit():
        params["year"] = year
    try:
        resp = _get(f"{TMDB_BASE}/search/movie", params=params)
        if resp.status_code == 200:
            results = resp.json().get("results", [])
            if results:
                return results[0]["id"]
    except Exception:
        pass
    return None


def get_tmdb_detail(tmdb_id: int, api_key: str) -> dict | None:
    """获取 TMDB 电影详情（中文）。"""
    params = {"api_key": api_key, "language": "zh-CN", "append_to_response": "credits"}
    try:
        resp = _get(f"{TMDB_BASE}/movie/{tmdb_id}", params=params)
        if resp.status_code != 200:
            return None
        d = resp.json()
        en_params = {"api_key": api_key, "language": "en-US"}
        en_resp = _get(f"{TMDB_BASE}/movie/{tmdb_id}", params=en_params)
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
            c.get("name", c) if isinstance(c, dict) else c
            for c in d.get("production_countries", [])
        ) or " / ".join(
            c.get("iso_3166_1", "") for c in d.get("production_countries", [])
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

        return {
            "title": title_cn,
            "rating_val": str(round(vote_avg, 1)),
            "votes": str(vote_count),
            "directors": directors,
            "casts": casts,
            "genres": genres,
            "countries": countries,
            "languages": languages,
            "durations": f"{duration}分钟" if duration else "",
            "pubdate": pubdate,
            "year": year,
            "original_title": original_title,
            "aka": en_d.get("title", original_title)
            if en_d.get("title", original_title) != original_title
            else original_title,
            "summary": overview,
            "cover_url": poster,
            "url": f"https://www.themoviedb.org/movie/{tmdb_id}",
        }
    except Exception:
        return None


def main():
    parser = argparse.ArgumentParser(description="TMDB 电影详情获取器")
    parser.add_argument("limit", nargs="?", type=int, default=300, help="获取数量上限")
    parser.add_argument("api_key", nargs="?", help="TMDB API Key（也可通过 .env 设置）")
    args = parser.parse_args()

    api_key = args.api_key or os.environ.get("TMDB_API_KEY", "")
    if not api_key:
        print("请设置 TMDB_API_KEY 环境变量，或作为命令行参数传入")
        print("  免费注册: https://www.themoviedb.org/settings/api")
        print("  python pipelines/movie/crawler/tmdb_fetch.py 300 YOUR_API_KEY")
        return 1

    if not IDS_FILE.exists():
        print(f"❌ ID 文件不存在: {IDS_FILE}")
        print("  请先运行: python pipelines/movie/crawler/discover_movies.py")
        return 1

    with open(IDS_FILE, encoding="utf-8") as f:
        all_ids = json.load(f)
    sorted_ids = sorted(
        all_ids, key=lambda x: float(x.get("rating", 0) or 0), reverse=True
    )
    to_fetch = sorted_ids[: args.limit]
    print(f"共 {len(all_ids)} 个豆瓣ID, TMDB 搜索前 {len(to_fetch)} 个")

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    rows = []
    skipped = success = not_found = 0
    for i, item in enumerate(to_fetch):
        title = item.get("title", "")
        tag = item.get("source", "")
        year = item.get("year", "")

        tmdb_id = search_tmdb(title, api_key, year)
        if not tmdb_id:
            not_found += 1
            print(f"  [{i + 1}] NOT_FOUND: {title} ({not_found} total)")
            skipped += 1
            time.sleep(0.5)
            continue

        detail = get_tmdb_detail(tmdb_id, api_key)
        if not detail:
            skipped += 1
            time.sleep(0.3)
            continue

        tag = auto_tag(detail["rating_val"], detail["genres"], detail["countries"])
        rows.append(
            [
                detail["title"],
                detail["rating_val"],
                detail["votes"],
                detail["directors"],
                detail["casts"],
                detail["genres"],
                detail["countries"],
                detail["languages"],
                detail["durations"],
                detail["pubdate"],
                detail["year"],
                detail["original_title"],
                detail["aka"],
                "",  # 短评
                detail["summary"],
                "",  # 评论数（TMDB 不直接提供）
                detail["cover_url"],
                detail["url"],
                tag,
            ]
        )
        success += 1
        print(f"  [{success}] {detail['title'][:25]} TMDB={detail['rating_val']} tag={tag}")

        time.sleep(0.3)  # TMDB free tier: ~40 req/10s

    with open(OUT_FILE, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(COLUMNS)
        w.writerows(rows)

    print(f"\n[OK] TMDB: {success} 条匹配, {not_found} 条未找到, {skipped - not_found} 条详情失败")
    print(f"  写入 {OUT_FILE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
