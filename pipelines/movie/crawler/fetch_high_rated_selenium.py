"""
用 Selenium 登录豆瓣后，通过登录 Cookie 调用移动端 API 补全高分电影详情。
==================================================================
1. 复用 selenium_crawler.py 的登录流程保存/加载 Cookie
2. 读取 discovered_ids.json，筛选评分 >= 8.5 的电影
3. 用 requests.Session 携带登录 Cookie 请求豆瓣移动端 API
4. 合并现有 movies_enriched.csv，输出更新后的完整数据
5. 自动运行 pipelines/movie/analyzer/analyze.py 刷新 dashboard
"""

import csv
import json
import os
import pickle
import random
import re
import subprocess
import sys
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.edge.options import Options

# ---- 路径 ----
PROJ_ROOT = Path(__file__).parent.parent.parent.parent  # project root
COOKIE_FILE = PROJ_ROOT / "data" / "external" / "douban.pkl"
IDS_JSON = PROJ_ROOT / "data" / "raw" / "movie" / "discovered_ids.json"
EXISTING_CSV = PROJ_ROOT / "data" / "raw" / "movie" / "movies_enriched.csv"
OUT_CSV = PROJ_ROOT / "data" / "raw" / "movie" / "movies_enriched.csv"
ANALYZE_SCRIPT = PROJ_ROOT / "pipelines" / "movie" / "analyzer" / "analyze.py"
os.makedirs(COOKIE_FILE.parent, exist_ok=True)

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
]

API_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
    "Referer": "https://m.douban.com/",
}


# ============================================================
# WebDriver & Cookie（复用 selenium_crawler.py）
# ============================================================


def create_driver(headless: bool = False) -> webdriver.Edge:
    opts = Options()
    if headless:
        opts.add_argument("--headless=new")
    opts.add_argument("--disable-blink-features=AutomationControlled")
    opts.add_experimental_option("excludeSwitches", ["enable-automation"])
    opts.add_experimental_option("useAutomationExtension", False)
    opts.add_argument("--window-size=1400,900")
    opts.add_argument(
        "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36 Edg/126.0.0.0"
    )
    driver = webdriver.Edge(options=opts)
    driver.execute_cdp_cmd(
        "Page.addScriptToEvaluateOnNewDocument",
        {"source": "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"},
    )
    return driver


def load_cookies(driver: webdriver.Edge) -> bool:
    if not COOKIE_FILE.exists():
        return False
    try:
        driver.get("https://movie.douban.com/")
        time.sleep(1)
        with open(COOKIE_FILE, "rb") as f:
            cookies = pickle.load(f)
        added = 0
        for c in cookies:
            try:
                if "domain" in c and c["domain"].startswith("."):
                    c["domain"] = c["domain"][1:]
                if "expiry" in c:
                    c["expiry"] = int(c["expiry"])
                if "sameSite" in c:
                    del c["sameSite"]
                driver.add_cookie(c)
                added += 1
            except Exception:
                pass
        print(f"  🍪 加载 {added}/{len(cookies)} 个 Cookie")
        return added > 3
    except Exception as e:
        print(f"  ⚠️ Cookie 加载失败: {e}")
        return False


def save_cookies(driver: webdriver.Edge):
    cookies = driver.get_cookies()
    with open(COOKIE_FILE, "wb") as f:
        pickle.dump(cookies, f)
    print(f"  💾 已保存 {len(cookies)} 个 Cookie → {COOKIE_FILE}")


def check_login(driver: webdriver.Edge) -> bool:
    try:
        driver.get("https://movie.douban.com/top250?start=0")
        time.sleep(3)
        html = driver.page_source
        ok = "grid_view" in html and len(html) > 10000
        if not ok:
            return False
        soup = BeautifulSoup(html, "lxml")
        items = soup.select("ol.grid_view li")
        return len(items) >= 20
    except Exception:
        return False


def interactive_login(driver: webdriver.Edge) -> bool:
    print()
    print("=" * 60)
    print("  🔐 请在浏览器中登录豆瓣")
    print("  （扫码或输入手机号/密码，120 秒超时）")
    print("=" * 60)

    driver.get("https://accounts.douban.com/passport/login")
    print("\n  ⏳ 等待登录...")

    logged_in = False
    for i in range(120):
        time.sleep(1)
        url = driver.current_url
        if (
            "movie.douban.com" in url
            or ("douban.com" in url and "login" not in url and "accounts" not in url)
        ) and check_login(driver):
            logged_in = True
            print(f"\n  ✅ 登录成功！（{i + 1}s）")
            break
        if i == 5:
            print("  💡 提示：请在浏览器窗口中找到登录表单并完成登录")
        if i % 20 == 19 and i > 0:
            print(f"  ... {i + 1}s")

    if not logged_in:
        time.sleep(2)
        logged_in = check_login(driver)

    if logged_in:
        save_cookies(driver)
        return True
    else:
        print("\n  ❌ 登录失败/超时")
        return False


def build_requests_session(driver: webdriver.Edge) -> requests.Session:
    """把 Selenium 的登录 Cookie 同步到 requests.Session。"""
    session = requests.Session()
    session.headers.update(API_HEADERS)
    for c in driver.get_cookies():
        session.cookies.set(c["name"], c["value"], domain=c.get("domain", ""))
    return session


# ============================================================
# 数据加载与合并
# ============================================================


def load_existing() -> dict[str, dict]:
    if not EXISTING_CSV.exists():
        return {}
    existing: dict[str, dict] = {}
    with open(EXISTING_CSV, encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            url = row.get("详情URL", "")
            m = re.search(r"/subject/(\d+)/?", url)
            if m:
                existing[m.group(1)] = row
    return existing


def extract_api_fields(data: dict) -> dict[str, str]:
    rating = data.get("rating", {}) or {}
    pic = data.get("pic", {}) or {}
    cover = data.get("cover_url", "") or pic.get("large", "")
    return {
        "title": data.get("title", ""),
        "rating_val": str(rating.get("value", "")),
        "votes": str(rating.get("count", "")),
        "directors": " / ".join(d.get("name", "") for d in (data.get("directors") or [])),
        "casts": " / ".join(a.get("name", "") for a in (data.get("actors") or [])[:10]),
        "genres": " / ".join(data.get("genres") or []),
        "countries": " / ".join(data.get("countries") or []),
        "languages": " / ".join(data.get("languages") or []),
        "durations": " / ".join(data.get("durations") or []),
        "pubdate": " / ".join(data.get("pubdate") or []),
        "year": str(data.get("year", "")),
        "original_title": data.get("original_title", ""),
        "aka": " / ".join(data.get("aka") or []),
        "summary": (data.get("intro") or "")[:500],
        "comment_count": str(data.get("comment_count", "")),
        "cover_url": cover,
        "url": f"https://movie.douban.com/subject/{data.get('id', '')}/",
    }


def row_from_detail(detail: dict, fallback_title: str = "", fallback_rating: str = "") -> list:
    return [
        detail.get("title") or fallback_title,
        detail.get("rating_val") or fallback_rating,
        detail.get("votes", ""),
        detail.get("directors", ""),
        detail.get("casts", ""),
        detail.get("genres", ""),
        detail.get("countries", ""),
        detail.get("languages", ""),
        detail.get("durations", ""),
        detail.get("pubdate", ""),
        detail.get("year", ""),
        detail.get("original_title", ""),
        detail.get("aka", ""),
        "",  # 短评
        detail.get("summary", ""),
        detail.get("comment_count", ""),
        detail.get("cover_url", ""),
        detail.get("url", ""),
    ]


def main():
    print("=" * 60)
    print("  用 Selenium + 登录 Cookie 接入高分电影")
    print("=" * 60)

    # 1. 登录
    driver = create_driver(headless=False)
    try:
        logged_in = False
        if COOKIE_FILE.exists():
            print("\n📂 发现已保存的 Cookie，尝试加载...")
            if load_cookies(driver):
                logged_in = check_login(driver)
                if logged_in:
                    print("  ✅ Cookie 有效，跳过登录")
                else:
                    print("  ⚠️ Cookie 已过期，需要重新登录")
            else:
                print("  ⚠️ Cookie 加载失败")

        if not logged_in:
            logged_in = interactive_login(driver)

        if not logged_in:
            print("\n❌ 无法登录，退出。")
            return

        # 2. 构建 requests session
        session = build_requests_session(driver)
        print("\n  🌐 已同步 Cookie 到 requests session")

        # 3. 读取待补全的电影
        with open(IDS_JSON, encoding="utf-8") as f:
            discovered = json.load(f)

        high_rated = [m for m in discovered if float(m.get("rating", 0) or 0) >= 8.5]
        high_rated.sort(key=lambda x: float(x.get("rating", 0) or 0), reverse=True)
        existing = load_existing()
        to_fetch = [m for m in high_rated if m["id"] not in existing]

        print(f"\n  discovered_ids: {len(discovered)} 部")
        print(f"  评分 >= 8.5: {len(high_rated)} 部")
        print(f"  已有详情: {len(existing)} 部")
        print(f"  待补全: {len(to_fetch)} 部")

        # 4. 批量请求 API
        merged: dict[str, list] = {
            sid: [row.get(col, "") for col in COLUMNS] for sid, row in existing.items()
        }
        success = 0
        fail = 0

        for i, item in enumerate(to_fetch):
            sid = item["id"]
            try:
                resp = session.get(
                    f"https://m.douban.com/rexxar/api/v2/movie/{sid}",
                    params={"for_mobile": "1"},
                    timeout=15,
                )
                if resp.status_code == 200:
                    detail = extract_api_fields(resp.json())
                    merged[sid] = row_from_detail(
                        detail, item.get("title", ""), str(item.get("rating", ""))
                    )
                    success += 1
                    title = detail.get("title") or item.get("title", "")
                    print(f"  [{i + 1:3d}/{len(to_fetch)}] ✅ {title[:30]:30s} ⭐{merged[sid][1]}")
                else:
                    fail += 1
                    print(
                        f"  [{i + 1:3d}/{len(to_fetch)}] ❌ {item.get('title', '?')[:30]:30s} status={resp.status_code}"
                    )
            except Exception as e:
                fail += 1
                print(f"  [{i + 1:3d}/{len(to_fetch)}] ❌ {item.get('title', '?')[:30]:30s} {e}")

            time.sleep(random.uniform(0.8, 2.0))
            if (i + 1) % 50 == 0 and i + 1 < len(to_fetch):
                print("  --- 冷却 20s ---")
                time.sleep(20)

        # 5. 写入 CSV
        rows = list(merged.values())
        rows.sort(key=lambda r: float(r[1]) if r[1] else 0, reverse=True)
        with open(OUT_CSV, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(COLUMNS)
            writer.writerows(rows)

        print(f"\n{'=' * 60}")
        print(f"  ✅ 写入 {OUT_CSV}")
        print(f"  总计: {len(rows)} 部 | 新增成功: {success} | 失败: {fail}")
        print(f"{'=' * 60}")

        # 6. 运行 analyze.py
        print("\n  正在刷新 web 分析数据...")
        result = subprocess.run([sys.executable, str(ANALYZE_SCRIPT)], cwd=PROJ_ROOT)
        if result.returncode == 0:
            print("\n  ✅ 分析数据已刷新")
        else:
            print("\n  ⚠️ analyze.py 执行失败，请手动运行")

    finally:
        driver.quit()


if __name__ == "__main__":
    main()
