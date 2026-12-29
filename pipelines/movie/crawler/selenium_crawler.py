"""
Selenium 豆瓣 Top250 爬虫 v2
==============================
使用 Edge 浏览器 + 手动登录（仅首次），持久化 Cookie 后全自动爬取。

用法:
  python selenium_crawler.py              # 自动：有 Cookie 直接用，无则提示登录
  python selenium_crawler.py --login      # 强制重新登录
  python selenium_crawler.py --headless   # 无头模式（需已有有效 Cookie）

首次运行需要你在弹出的浏览器中扫码/输入账号登录豆瓣。
登录成功后 Cookie 保存到 cookies/douban.pkl，后续自动复用。
"""

import argparse
import csv
import os
import pickle
import random
import sys
import time
from pathlib import Path

from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.edge.options import Options

# 支持直接运行脚本时导入 crawler 包
sys.path.insert(0, str(Path(__file__).parent.parent))

from crawler.douban_api import fetch_and_extract
from crawler.douban_parser import parse_top250_list
from crawler.schema import MOVIE_COLUMNS, normalize_row, year_info_to_parts

# ---- 路径 ----
PROJ_ROOT = Path(__file__).parent.parent.parent.parent  # project root
COOKIE_DIR = PROJ_ROOT / "data" / "external"
COOKIE_FILE = COOKIE_DIR / "douban.pkl"
DATA_DIR = PROJ_ROOT / "data" / "raw" / "movie"
OUT_CSV = DATA_DIR / "movies_top250.csv"
os.makedirs(COOKIE_DIR, exist_ok=True)
os.makedirs(DATA_DIR, exist_ok=True)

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
# WebDriver 工厂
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
        {
            "source": """
            Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
        """
        },
    )
    return driver


# ============================================================
# Cookie 管理
# ============================================================


def load_cookies(driver: webdriver.Edge) -> bool:
    """加载 Cookie 到浏览器。返回 True 表示加载成功。"""
    if not COOKIE_FILE.exists():
        return False
    try:
        # 先访问豆瓣域名（Selenium 要求 Cookie 绑定到当前域）
        driver.get("https://movie.douban.com/")
        time.sleep(1)

        with open(COOKIE_FILE, "rb") as f:
            cookies = pickle.load(f)

        added = 0
        for c in cookies:
            try:
                # 修正 domain：去掉开头的 . 如果 Selenium 不接受
                if "domain" in c and c["domain"].startswith("."):
                    c["domain"] = c["domain"][1:]
                # 确保 expiry 是数字
                if "expiry" in c:
                    c["expiry"] = int(c["expiry"])
                if "sameSite" in c:
                    del c["sameSite"]  # Selenium 可能不支持这个字段
                driver.add_cookie(c)
                added += 1
            except Exception:
                pass

        print(f"  🍪 加载 {added}/{len(cookies)} 个 Cookie")
        return added > 3  # 至少要有几个有效 Cookie
    except Exception as e:
        print(f"  ⚠️ Cookie 加载失败: {e}")
        return False


def save_cookies(driver: webdriver.Edge):
    """保存当前浏览器 Cookie 到文件。"""
    cookies = driver.get_cookies()
    with open(COOKIE_FILE, "wb") as f:
        pickle.dump(cookies, f)
    print(f"  💾 已保存 {len(cookies)} 个 Cookie → {COOKIE_FILE}")


def check_login(driver: webdriver.Edge) -> bool:
    """通过访问 Top250 页面检查是否已登录。"""
    try:
        driver.get("https://movie.douban.com/top250?start=0")
        time.sleep(3)
        html = driver.page_source
        # 登录成功 → 页面包含 grid_view 且长度 > 5000
        ok = "grid_view" in html and len(html) > 10000
        if ok:
            # 再检查是否真的有电影条目
            soup = BeautifulSoup(html, "lxml")
            items = soup.select("ol.grid_view li")
            return len(items) >= 20  # 每页至少应有 20+ 部
        return False
    except Exception:
        return False


# ============================================================
# 交互式登录
# ============================================================


def interactive_login(driver: webdriver.Edge) -> bool:
    """打开豆瓣登录页，等待用户手动完成登录。"""
    print()
    print("=" * 60)
    print("  🔐 请在浏览器中登录豆瓣")
    print("  （扫码或输入手机号/密码，120 秒超时）")
    print("=" * 60)

    # 豆瓣登录页
    driver.get("https://accounts.douban.com/passport/login")
    print("\n  ⏳ 等待登录...")

    logged_in = False
    for i in range(120):
        time.sleep(1)
        url = driver.current_url

        # 登录成功后通常跳转到豆瓣首页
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
        print("\n  ⚠️ 等待超时，尝试手动验证...")
        time.sleep(2)
        logged_in = check_login(driver)

    if logged_in:
        save_cookies(driver)
        return True
    else:
        print("\n  ❌ 登录失败/超时")
        return False


def clean_text(text: str) -> str:
    if not isinstance(text, str):
        text = str(text)
    for ch in ["\xa0", "　", "​", "﻿"]:
        text = text.replace(ch, " ")
    return " ".join(text.split())


# ============================================================
# 主爬取流程
# ============================================================


def merge_movie_data(m: dict, api_data: dict[str, str]) -> dict[str, str]:
    """合并列表页数据与 API 数据，返回标准字段 dict。"""
    year_parts = year_info_to_parts(m.get("year_info", ""))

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


def crawl_all_pages(driver: webdriver.Edge, store=None) -> list[list]:
    """遍历 10 页 Top250，返回所有电影行。

    若传入 MovieStore，会自动跳过已存在的 subject_id，并把新行合并入库。
    """
    all_rows = []
    api_enabled = True
    skipped = 0

    for page in range(10):
        start = page * 25
        url = f"https://movie.douban.com/top250?start={start}"
        print(f"\n[第 {page + 1}/10 页] {url}")

        try:
            driver.get(url)
            time.sleep(random.uniform(2.0, 3.5))
        except Exception as e:
            print(f"  ❌ 页面加载失败: {e}")
            continue

        html = driver.page_source
        movies = parse_top250_list(html)
        print(f"  📄 解析到 {len(movies)} 部")

        if len(movies) < 20:
            print("  ⚠️ 数量异常（预期 25），可能被反爬，尝试继续...")

        for m in movies:
            sid = m.get("id", "")

            # 使用 MovieStore 跳过已存在
            if store and sid and store.exists(subject_id=sid):
                skipped += 1
                print(f"    ⏭️  跳过已存在 [{sid}] {m.get('title', '')}")
                continue

            api_data: dict[str, str] = {}

            if api_enabled and sid:
                api_data = fetch_and_extract(sid, delay=False)
                if not api_data:
                    print("    ⚠️ API 无数据，后续仅使用列表页数据")
                    api_enabled = False
                time.sleep(random.uniform(1.2, 2.5))

            row = merge_movie_data(m, api_data)

            if store and sid:
                store.merge(row, source="douban", source_id=sid)

            all_rows.append(normalize_row(row))

            tag = "API" if api_data else "HTML"
            print(
                f"    [{tag}] {row['片名'][:20]:20s} ⭐{row['评分']:4s}  🎬{(row['导演'] or '-')[:18]}"
            )

        # 页间延时
        if page < 9:
            delay = random.uniform(2.0, 4.0)
            print(f"  💤 等待 {delay:.1f}s...")
            time.sleep(delay)

    print(f"\n  跳过已存在: {skipped} 部")
    return all_rows


# ============================================================
# 主入口
# ============================================================


def main():
    parser = argparse.ArgumentParser(description="豆瓣 Top250 Selenium 爬虫")
    parser.add_argument("--login", action="store_true", help="强制重新登录")
    parser.add_argument("--headless", action="store_true", help="无头模式")
    parser.add_argument(
        "--use-store",
        action="store_true",
        default=True,
        help="使用 MovieStore 去重合并（默认开启）",
    )
    parser.add_argument(
        "--no-use-store",
        action="store_true",
        help="关闭 MovieStore",
    )
    args = parser.parse_args()

    use_store = args.use_store and not args.no_use_store

    print("=" * 60)
    print("  豆瓣 Top250 Selenium 爬虫 v2")
    print("=" * 60)
    print(f"  使用 MovieStore: {use_store}")

    # 如果强制登录，删除旧 Cookie
    if args.login and COOKIE_FILE.exists():
        COOKIE_FILE.unlink()
        print("  🗑️ 已删除旧 Cookie")

    driver = create_driver(headless=args.headless)

    # 加载 MovieStore
    store = None
    if use_store:
        try:
            sys.path.insert(0, str(PROJ_ROOT))
            from pipelines.movie.core.movie_store import MovieStore

            store = MovieStore()
            print(f"  MovieStore 已加载: {len(store.rows)} 部")
        except Exception as e:
            print(f"  ⚠️ MovieStore 加载失败: {e}，回退到旧版逻辑")

    try:
        # Step 1: 尝试用已有 Cookie
        logged_in = False
        if COOKIE_FILE.exists() and not args.login:
            print("\n📂 发现已保存的 Cookie，尝试加载...")
            if load_cookies(driver):
                logged_in = check_login(driver)
                if logged_in:
                    print("  ✅ Cookie 有效，跳过登录")
                else:
                    print("  ⚠️ Cookie 已过期")
            else:
                print("  ⚠️ Cookie 加载失败")

        # Step 2: 需要登录
        if not logged_in:
            logged_in = interactive_login(driver)

        if not logged_in:
            print("\n❌ 无法登录，退出。")
            return

        # Step 3: 爬取
        print(f"\n{'=' * 60}")
        print("  🕷️ 开始爬取 Top250...")
        print(f"{'=' * 60}")
        all_rows = crawl_all_pages(driver, store=store)

        # Step 4: 保存
        if store:
            store.save()
            print(f"\n  MovieStore 已保存，当前共 {len(store.rows)} 部")
        elif all_rows:
            cleaned = [[clean_text(c) for c in row] for row in all_rows]
            with open(OUT_CSV, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f)
                writer.writerow([clean_text(c) for c in MOVIE_COLUMNS])
                writer.writerows(cleaned)

        if all_rows or store:
            print(f"\n{'=' * 60}")
            print(f"  ✅ 完成！本次新增 {len(all_rows)} 部")
            print(f"  输出: {OUT_CSV if not store else 'MovieStore'}")
            print(f"{'=' * 60}")
        else:
            print("\n❌ 未获取到任何数据")

    except KeyboardInterrupt:
        print("\n⚠️ 用户中断")
    except Exception as e:
        print(f"\n❌ 错误: {e}")
        import traceback

        traceback.print_exc()
    finally:
        driver.quit()


if __name__ == "__main__":
    main()
