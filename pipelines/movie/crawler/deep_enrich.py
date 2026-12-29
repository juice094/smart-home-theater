"""
豆瓣电影详情页深度补全
======================
对 API 初补后仍缺失字段或海报的电影，使用 Selenium 访问豆瓣详情页
进行二次爬取，补全语言、片长、上映日期、简介、评论数、海报等字段。

输入：
  - data/raw/movie/movies_enriched.csv
  - data/raw/movie/enrichment_state.json

输出：
  - 更新后的 movies_enriched.csv
  - 更新后的 enrichment_state.json（deep_status: done/skipped/failed）

用法：
  python deep_enrich.py              # 深度补全所有 partial/failed 电影
  python deep_enrich.py --limit 20   # 只处理前 20 部
  python deep_enrich.py --headless   # 无头模式（需已有有效 Cookie）
"""

import argparse
import csv
import json
import random
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from bs4 import BeautifulSoup

# 支持直接运行脚本时导入 crawler 包
sys.path.insert(0, str(Path(__file__).parent.parent))

from crawler.douban_parser import extract_subject_id
from crawler.schema import MOVIE_COLUMNS, normalize_row
from crawler.selenium_crawler import check_login, create_driver, interactive_login, load_cookies

PROJ_ROOT = Path(__file__).parent.parent.parent.parent  # project root
DATA_DIR = PROJ_ROOT / "data" / "raw" / "movie"
IN_CSV = DATA_DIR / "movies_enriched.csv"
STATE_JSON = DATA_DIR / "enrichment_state.json"

DEEP_FIELDS = ["语言", "片长", "上映日期", "简介", "评论数", "封面URL"]
COOKIE_FILE = PROJ_ROOT / "data" / "external" / "douban.pkl"


def load_state() -> dict:
    if not STATE_JSON.exists():
        return {"subjects": {}, "version": 1}
    try:
        with open(STATE_JSON, encoding="utf-8") as f:
            data = json.load(f)
            data.setdefault("subjects", {})
            return data
    except Exception:
        return {"subjects": {}, "version": 1}


def save_state(state: dict):
    with open(STATE_JSON, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def load_movies() -> dict[str, dict]:
    """读取 enriched CSV，按 subject ID 索引。"""
    movies: dict[str, dict] = {}
    if not IN_CSV.exists():
        return movies
    with open(IN_CSV, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            sid = extract_subject_id(row.get("详情URL", ""))
            if sid:
                movies[sid] = row
    return movies


def needs_deep_enrich(row: dict, state_entry: dict | None) -> bool:
    """判断一部电影是否需要详情页补全。"""
    if state_entry and state_entry.get("deep_status") == "done":
        return False
    return any(not str(row.get(field, "")).strip() for field in DEEP_FIELDS)


def _text(node) -> str:
    return node.get_text(strip=True) if node else ""


def parse_info_section(info_html: str) -> dict[str, str]:
    """解析豆瓣详情页 #info 区域，提取成对字段。"""
    soup = BeautifulSoup(info_html, "lxml")
    result: dict[str, str] = {}

    # 按 <br/> 拆分行
    for br in soup.find_all("br"):
        br.replace_with("\n")
    text = soup.get_text("\n", strip=True)

    for line in text.split("\n"):
        line = line.strip()
        if ":" in line or "：" in line:
            # 兼容中文冒号
            key, _, val = re.split(r"[:：]", line, maxsplit=1)
            key = key.strip()
            val = val.strip()
            result[key] = val
    return result


def parse_detail_page(html: str) -> dict[str, str]:
    """从豆瓣电影详情页 HTML 提取字段。"""
    soup = BeautifulSoup(html, "lxml")
    result: dict[str, str] = {}

    # 海报
    poster_img = soup.select_one("#mainpic img") or soup.select_one("img[rel='v:image']")
    if poster_img:
        src = poster_img.get("src") or poster_img.get("data-src", "")
        # 豆瓣对 .jpg 直链风控较严，.webp 兼容性更好
        result["封面URL"] = str(src).replace(".jpg", ".webp") if src else ""

    # 简介：优先全展开版本
    summary = ""
    for selector in ["#link-report > span.all.hidden", "[property='v:summary']", "#link-report"]:  # noqa: E501
        node = soup.select_one(selector)
        if node:
            summary = _text(node)
            if summary:
                break
    result["简介"] = summary[:500]

    # 评分人数
    votes_node = soup.select_one("[property='v:votes']")
    result["评分人数"] = _text(votes_node)

    # 评论数：从短评区标题提取，如 "XXX 条"
    comment_count = ""
    comments_header = soup.select_one("#comments-section h2")
    if comments_header:
        m = re.search(r"(\d+)", _text(comments_header))
        if m:
            comment_count = m.group(1)
    result["评论数"] = comment_count

    # info 区域
    info = soup.select_one("#info")
    if info:
        info_map = parse_info_section(str(info))

        # 导演
        directors = info_map.get("导演", "")
        result["导演"] = " / ".join(a.strip() for a in directors.split("/") if a.strip())

        # 主演
        casts = info_map.get("主演", "")
        result["主演"] = " / ".join(a.strip() for a in casts.split("/") if a.strip())

        # 类型
        genres = " / ".join(_text(g) for g in soup.select("[property='v:genre']"))
        result["类型"] = genres

        # 制片国家
        country = info_map.get("制片国家/地区", "")
        result["制片国家"] = " / ".join(c.strip() for c in country.split("/") if c.strip())

        # 语言
        language = info_map.get("语言", "")
        result["语言"] = " / ".join(lang.strip() for lang in language.split("/") if lang.strip())

        # 上映日期
        release_dates = [_text(n) for n in soup.select("[property='v:initialReleaseDate']")]
        result["上映日期"] = " / ".join(release_dates)

        # 片长
        runtime_node = soup.select_one("[property='v:runtime']")
        result["片长"] = _text(runtime_node)
        if not result["片长"]:
            duration = info_map.get("片长", "")
            result["片长"] = duration

        # 又名
        aka = info_map.get("又名", "")
        result["又名"] = " / ".join(a.strip() for a in aka.split("/") if a.strip())

    # 年份：从 <span class="year"> 提取
    year_node = soup.select_one("span.year")
    if year_node:
        year_text = _text(year_node)
        m = re.search(r"(\d{4})", year_text)
        if m:
            result["年份"] = m.group(1)

    # 原名
    title_node = soup.select_one("span[property='v:itemreviewed']")
    if title_node:
        result["片名"] = _text(title_node)

    return result


def merge_rows(base: dict[str, str], web: dict[str, str]) -> dict[str, str]:
    """用网页数据补全 base 中的空字段，不覆盖已有值。"""
    merged = dict(base)
    for field in DEEP_FIELDS + ["导演", "主演", "类型", "制片国家", "年份", "片名", "又名", "评分人数"]:
        val = str(web.get(field, "")).strip()
        if val and not str(merged.get(field, "")).strip():
            merged[field] = val
    return merged


def update_deep_state(state: dict, sid: str, row: dict, deep_status: str):
    """更新深度补全状态。"""
    entry = state["subjects"].setdefault(sid, {})
    entry["deep_status"] = deep_status
    entry["deep_missing_fields"] = [f for f in DEEP_FIELDS if not str(row.get(f, "")).strip()]
    entry["last_deep_at"] = datetime.now(timezone.utc).isoformat()
    # 同步总体状态
    core_missing = [f for f in ["片名", "评分", "导演", "类型"] if not str(row.get(f, "")).strip()]
    deep_missing = entry["deep_missing_fields"]
    if core_missing:
        entry["status"] = "failed"
    elif deep_missing:
        entry["status"] = "partial"
    else:
        entry["status"] = "success"


def main():
    parser = argparse.ArgumentParser(description="豆瓣详情页深度补全")
    parser.add_argument("--limit", type=int, default=0, help="最多处理 N 部（0 表示不限制）")
    parser.add_argument("--headless", action="store_true", help="无头模式")
    parser.add_argument(
        "--use-store",
        action="store_true",
        default=True,
        help="使用 MovieStore 管理深度补全状态（默认开启）",
    )
    parser.add_argument(
        "--no-use-store",
        action="store_true",
        help="关闭 MovieStore",
    )
    args = parser.parse_args()

    use_store = args.use_store and not args.no_use_store

    print("=" * 60)
    print("  豆瓣详情页深度补全")
    print("=" * 60)
    print(f"  使用 MovieStore: {use_store}")

    movies = load_movies()
    state = load_state()

    # 加载 MovieStore，用于跨源判断字段是否已补全
    store = None
    if use_store:
        try:
            sys.path.insert(0, str(PROJ_ROOT))
            from pipelines.movie.core.movie_store import MovieStore

            store = MovieStore()
            print(f"  MovieStore 已加载: {len(store.rows)} 部")
        except Exception as e:
            print(f"  ⚠️ MovieStore 加载失败: {e}，回退到旧版逻辑")

    # 找出需要深度补全的电影
    targets: list[tuple[str, dict]] = []
    for sid, row in movies.items():
        entry = state["subjects"].get(sid)

        # 如果 MovieStore 中该影片深度字段已完整，直接跳过
        if store:
            store_row = store.find(subject_id=sid)
            if store_row and not needs_deep_enrich(store_row, None):
                continue

        if needs_deep_enrich(row, entry):
            targets.append((sid, row))

    if not targets:
        print("  ℹ️ 没有需要深度补全的电影")
        return

    # 按评分降序，优先补全高分电影
    targets.sort(key=lambda x: float(x[1].get("评分", 0) or 0), reverse=True)
    if args.limit > 0:
        targets = targets[: args.limit]

    print(f"  需要深度补全: {len(targets)} 部")

    if not COOKIE_FILE.exists():
        print(f"  ⚠️ 未找到 Cookie 文件: {COOKIE_FILE}")
        print("  首次运行需要登录豆瓣，请在弹出的浏览器中完成登录。")

    driver = create_driver(headless=args.headless)
    try:
        logged_in = False
        if COOKIE_FILE.exists():
            print("\n📂 发现已保存的 Cookie，尝试加载...")
            if load_cookies(driver):
                logged_in = check_login(driver)
                if logged_in:
                    print("  ✅ Cookie 有效，跳过登录")
                else:
                    print("  ⚠️ Cookie 已过期")

        if not logged_in:
            logged_in = interactive_login(driver)

        if not logged_in:
            print("\n❌ 无法登录，退出。")
            return

        success = 0
        partial = 0
        failed = 0
        skipped = 0

        for i, (sid, row) in enumerate(targets):
            url = f"https://movie.douban.com/subject/{sid}/"
            print(f"\n[{i + 1}/{len(targets)}] {row.get('片名', '?')[:25]:25s} {url}")

            try:
                driver.get(url)
                time.sleep(random.uniform(2.0, 3.5))
                html = driver.page_source

                # 检查是否被反爬或页面不存在
                if "检测到有异常请求" in html or "验证码" in html:
                    print("  ⚠️ 触发反爬验证，跳过")
                    update_deep_state(state, sid, row, "failed")
                    failed += 1
                    continue

                web_data = parse_detail_page(html)
                merged = merge_rows(row, web_data)
                movies[sid] = merged

                # 同步合并到 MovieStore（如果启用）
                if store:
                    store.merge(merged, source="douban-web", source_id=sid)

                # 判断是否补全成功
                remaining_missing = [f for f in DEEP_FIELDS if not str(merged.get(f, "")).strip()]
                if not remaining_missing:
                    update_deep_state(state, sid, merged, "done")
                    success += 1
                    print("  ✅ 深度补全成功")
                else:
                    update_deep_state(state, sid, merged, "partial")
                    partial += 1
                    print(f"  🟡 部分补全，仍缺: {', '.join(remaining_missing)}")

            except Exception as e:
                print(f"  ❌ 异常: {e}")
                update_deep_state(state, sid, row, "failed")
                failed += 1

            # 限速
            if i < len(targets) - 1:
                delay = random.uniform(1.5, 3.0)
                if (i + 1) % 20 == 0:
                    delay += 15
                    print(f"  ⏸️  已处理 {i + 1} 部，额外冷却 15s...")
                time.sleep(delay)

            # 每 5 部保存一次进度
            if (i + 1) % 5 == 0:
                save_state(state)
                if store:
                    store.save()

        # 最终保存
        save_state(state)
        if store:
            store.save()

        # 写出更新后的 CSV（按评分降序）
        rows = list(movies.values())
        rows.sort(key=lambda r: float(r.get("评分", 0) or 0), reverse=True)
        with open(IN_CSV, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(MOVIE_COLUMNS)
            writer.writerows([normalize_row(r) for r in rows])

        print(f"\n{'=' * 60}")
        print("  深度补全完成！")
        print(f"  处理: {len(targets)} 部 | 成功: {success} | 部分: {partial} | 失败: {failed} | 跳过: {skipped}")
        print(f"  输出: {IN_CSV}")
        print(f"{'=' * 60}")

    finally:
        driver.quit()


if __name__ == "__main__":
    main()
