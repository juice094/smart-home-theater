"""
豆瓣 Top250 爬虫
=================
基于 requests + BeautifulSoup4，从豆瓣电影 Top250 列表页提取电影信息。

输出字段（18 项，与 crawler.schema.MOVIE_COLUMNS 一致）：
  片名、评分、评分人数、导演、主演、类型、制片国家、语言、片长、上映日期、
  年份、原名、又名、短评、简介、评论数、封面URL、详情URL

反爬策略：
  - 伪装 User-Agent / Referer / Accept-Language
  - 请求间隔 1~3s 随机延时
  - 列表页无 PoW 验证，可直接解析
  - 详情补充数据通过移动端 API 获取

输出：data/raw/movie/movies_top250.csv（UTF-8 BOM，Excel 兼容）
"""

import csv
import os
import random
import sys
import time
from pathlib import Path

# 支持直接运行脚本时导入 crawler 包
sys.path.insert(0, str(Path(__file__).parent.parent))

import requests
from crawler.douban_api import fetch_and_extract
from crawler.douban_parser import parse_top250_list
from crawler.schema import MOVIE_COLUMNS, normalize_row, year_info_to_parts

# ---- 路径配置 ----
PROJ_ROOT = Path(__file__).parent.parent.parent.parent  # project root
DATA_DIR = PROJ_ROOT / "data" / "raw" / "movie"
os.makedirs(DATA_DIR, exist_ok=True)
OUT_PATH = DATA_DIR / "movies_top250.csv"

# 海报本地缓存目录（与 web proxy_image 共用）
POSTER_CACHE_DIR = PROJ_ROOT / "web" / "data" / "cache" / "posters"
os.makedirs(POSTER_CACHE_DIR, exist_ok=True)


# ---- 请求头 ----
HEADERS_WEB = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/126.0.0.0 Safari/537.36 Edg/126.0.0.0"
    ),
    "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Referer": "https://movie.douban.com/",
}


def clean_text(text: str) -> str:
    """清洗网页残留的 \xa0 / 零宽字符 / BOM 等不可见空白。"""
    if not isinstance(text, str):
        text = str(text)
    trans = {
        "\xa0": " ",
        "　": " ",
        "​": "",
        "‌": "",
        "‍": "",
        "﻿": "",
    }
    for old, new in trans.items():
        text = text.replace(old, new)
    return " ".join(text.split())


def fetch_list_page(start: int, session: requests.Session) -> str:
    """获取一页列表 HTML（start=0, 25, 50, ...）。"""
    url = f"https://movie.douban.com/top250?start={start}"
    resp = session.get(url, headers=HEADERS_WEB, timeout=15)
    resp.encoding = "utf-8"
    resp.raise_for_status()
    return resp.text


def _poster_cache_path(url: str) -> Path:
    """根据 URL 生成本地缓存路径。"""
    import hashlib

    ext = Path(url.split("?")[0]).suffix or ".jpg"
    key = hashlib.md5(url.encode("utf-8")).hexdigest()
    return POSTER_CACHE_DIR / f"{key}{ext}"


def _is_valid_image(content: bytes) -> bool:
    """校验是否为真实图片。"""
    if len(content) < 8:
        return False
    magic = content[:8]
    return (
        magic.startswith(b"\xff\xd8\xff")
        or magic.startswith(b"\x89PNG\r\n\x1a\n")
        or magic.startswith(b"GIF87a")
        or magic.startswith(b"GIF89a")
        or (magic.startswith(b"RIFF") and content[8:12] == b"WEBP")
    )


def download_poster(url: str, session: requests.Session) -> bool:
    """下载单张海报到本地缓存，返回是否成功。"""
    if not url:
        return False
    cache_path = _poster_cache_path(url)
    if cache_path.exists():
        content = cache_path.read_bytes()
        if _is_valid_image(content):
            return True
        cache_path.unlink()

    try:
        resp = session.get(
            url,
            headers={
                "Referer": "https://movie.douban.com/",
                "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8",
                "User-Agent": HEADERS_WEB["User-Agent"],
            },
            timeout=15,
        )
        resp.raise_for_status()
        content = resp.content
        if not _is_valid_image(content):
            return False
        cache_path.write_bytes(content)
        return True
    except Exception as exc:
        print(f"    ⚠️ 海报下载失败: {exc}")
        return False


def merge_movie_data(m: dict, api_data: dict[str, str]) -> dict[str, str]:
    """合并列表页数据与 API 数据，返回标准字段 dict。"""
    year_parts = year_info_to_parts(m.get("year_info", ""))

    # API 数据优先；API 缺失时使用列表页解析的字段
    row = {
        "片名": m.get("title", ""),
        "评分": api_data.get("评分") or m.get("rating", ""),
        "评分人数": api_data.get("评分人数") or m.get("votes", ""),
        "导演": api_data.get("导演") or m.get("director", ""),
        "主演": api_data.get("主演") or m.get("cast", ""),
        "类型": api_data.get("类型") or year_parts["类型"],
        "制片国家": api_data.get("制片国家") or year_parts["制片国家"],
        "语言": api_data.get("语言", ""),
        "片长": api_data.get("片长", ""),
        "上映日期": api_data.get("上映日期", ""),
        "年份": api_data.get("年份") or year_parts["年份"],
        "原名": api_data.get("原名", ""),
        "又名": api_data.get("又名", ""),
        "短评": m.get("quote", ""),
        "简介": api_data.get("简介", ""),
        "评论数": api_data.get("评论数", ""),
        # API 封面优先，API 缺失时使用列表页海报
        "封面URL": api_data.get("封面URL") or m.get("cover_url", ""),
        "详情URL": m.get("url", ""),
    }
    return {k: clean_text(v) for k, v in row.items()}


def main():
    session = requests.Session()
    session.headers.update(HEADERS_WEB)

    all_rows: list[list] = []
    api_enabled = True

    for page in range(10):
        start = page * 25
        print(f"[第 {page + 1} 页] start={start}")

        try:
            html = fetch_list_page(start, session)
        except requests.RequestException as exc:
            print(f"  ❌ 列表页请求失败: {exc}")
            continue

        movies = parse_top250_list(html)
        print(f"  📄 解析到 {len(movies)} 部")

        for m in movies:
            api_data: dict[str, str] = {}
            subject_id = m.get("id", "")

            if api_enabled and subject_id:
                api_data = fetch_and_extract(
                    subject_id,
                    session=session,
                    delay=False,
                )
                if not api_data:
                    # 仅当 API 明确返回 None 时才禁用；HTTP 错误仍可能是偶发
                    print("  ⚠️ API 无数据，后续仅使用列表页数据")
                    api_enabled = False
                time.sleep(random.uniform(1.0, 3.0))

            row = merge_movie_data(m, api_data)

            # 趁列表页会话有效，把海报下载到本地缓存
            cover_url = row.get("封面URL", "")
            if cover_url:
                ok = download_poster(cover_url, session)
                if ok:
                    print("    🖼️  海报已缓存")
                # 降低被风控概率：每下载一张海报稍作停顿
                time.sleep(random.uniform(0.3, 0.8))

            all_rows.append(normalize_row(row))

            src = "API" if api_data else "列表页"
            print(f"    [{src}] {row['片名']}  评分:{row['评分']}  导演:{row['导演'][:15]}")

        if not api_enabled:
            print("  ℹ️  API 已禁用，继续使用列表页数据")

        if page < 9:
            time.sleep(random.uniform(2.0, 4.0))

    # ---- 写入 CSV ----
    cleaned_cols = [clean_text(c) for c in MOVIE_COLUMNS]
    with open(OUT_PATH, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(cleaned_cols)
        writer.writerows(all_rows)

    print(f"\n{'=' * 60}")
    print(f"  ✅ 完成！共 {len(all_rows)} 部")
    print(f"  输出: {OUT_PATH}")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    main()
