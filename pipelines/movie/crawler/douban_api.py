"""
豆瓣移动端 API 封装
===================
统一调用 `https://m.douban.com/rexxar/api/v2/movie/{sid}`，避免在多个爬虫文件中重复实现。
"""

import random
import time

import requests

API_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
    "Referer": "https://m.douban.com/",
}

API_BASE_URL = "https://m.douban.com/rexxar/api/v2/movie"


def fetch_movie_detail(
    subject_id: str,
    session: requests.Session | None = None,
    timeout: int = 15,
) -> dict | None:
    """调用豆瓣移动端 API 获取单部电影详情。

    参数:
        subject_id: 豆瓣 subject id。
        session: 可选的 requests.Session，用于复用连接与 Cookie。
        timeout: 请求超时秒数。

    返回:
        API JSON dict，失败时返回 None。
    """
    if not subject_id or not subject_id.isdigit():
        return None

    url = f"{API_BASE_URL}/{subject_id}"
    req = session or requests
    try:
        resp = req.get(
            url,
            params={"for_mobile": "1"},
            headers=API_HEADERS,
            timeout=timeout,
        )
        if resp.status_code == 200:
            return resp.json()
        if resp.status_code in (403, 418):
            print(f"  ⚠️ API {resp.status_code}，可能被风控: subject={subject_id}")
        elif resp.status_code == 429:
            print(f"  ⚠️ API 429 限流: subject={subject_id}")
    except requests.RequestException as exc:
        print(f"  ❌ API 请求异常 subject={subject_id}: {exc}")
    except Exception as exc:
        print(f"  ❌ API 解析异常 subject={subject_id}: {exc}")
    return None


def extract_api_fields(data: dict) -> dict[str, str]:
    """从 API JSON 提取标准字段。

    返回字段与 crawler.schema.MOVIE_COLUMNS 对应，包含封面 URL。
    """
    if not data:
        return {}

    rating = data.get("rating", {}) or {}
    pic = data.get("pic", {}) or {}
    cover_url = pic.get("normal") or pic.get("large") or ""
    if cover_url.endswith(".jpg"):
        cover_url = cover_url[:-4] + ".webp"

    return {
        "评分": str(rating.get("value", "")),
        "评分人数": str(rating.get("count", "")),
        "导演": " / ".join(d.get("name", "") for d in (data.get("directors") or [])),
        "主演": " / ".join(a.get("name", "") for a in (data.get("actors") or [])[:10]),
        "类型": " / ".join(data.get("genres") or []),
        "制片国家": " / ".join(data.get("countries") or []),
        "语言": " / ".join(data.get("languages") or []),
        "片长": " / ".join(data.get("durations") or []),
        "上映日期": " / ".join(data.get("pubdate") or []),
        "年份": str(data.get("year", "")),
        "原名": data.get("original_title", ""),
        "又名": " / ".join(data.get("aka") or []),
        "简介": (data.get("intro") or "")[:500],
        "评论数": str(data.get("comment_count", "")),
        "封面URL": cover_url,
    }


def fetch_and_extract(
    subject_id: str,
    session: requests.Session | None = None,
    timeout: int = 15,
    delay: bool = True,
) -> dict[str, str]:
    """获取 API 数据并提取字段；可选在请求后随机延时。"""
    raw = fetch_movie_detail(subject_id, session=session, timeout=timeout)
    if delay:
        time.sleep(random.uniform(1.0, 2.5))
    return extract_api_fields(raw) if raw else {}
