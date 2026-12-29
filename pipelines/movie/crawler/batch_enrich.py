"""
分批调用移动 API 补充电影数据
=============================
每次 12 个请求，间隔 45 秒，避免触发速率限制。
"""

import csv
import random
import sys
import time
from pathlib import Path

# 支持直接运行脚本时导入 crawler 包
sys.path.insert(0, str(Path(__file__).parent.parent))

import requests
from crawler.douban_api import extract_api_fields, fetch_movie_detail
from crawler.douban_parser import extract_subject_id
from crawler.schema import MOVIE_COLUMNS, normalize_row

PROJ_ROOT = Path(__file__).parent.parent.parent.parent  # project root
DATA_DIR = PROJ_ROOT / "data" / "raw" / "movie"
IN_CSV = DATA_DIR / "movies_top250.csv"
OUT_CSV = DATA_DIR / "movies_enriched.csv"

BATCH = 12
COOLDOWN = 45


def main():
    if not IN_CSV.exists():
        print(f"❌ 输入文件不存在: {IN_CSV}")
        print("请先用 douban_spider.py / selenium_crawler.py 生成 Top250 数据。")
        sys.exit(1)

    with open(IN_CSV, encoding="utf-8-sig") as f:
        movies = list(csv.DictReader(f))

    ids = []
    for m in movies:
        sid = extract_subject_id(m.get("详情URL", ""))
        if sid:
            ids.append(sid)

    print(f"读取 {len(movies)} 部电影，有效 ID: {len(ids)}")
    total = len(ids)
    results: dict[str, dict[str, str]] = {}

    session = requests.Session()

    def save_progress():
        """保存当前已获取的数据到 CSV（用于中间结果持久化）。"""
        rows = []
        for m in movies:
            sid = extract_subject_id(m.get("详情URL", "")) or ""
            api = results.get(sid, {})
            row = {
                "片名": m.get("片名", ""),
                "评分": api.get("评分") or m.get("评分", ""),
                "评分人数": api.get("评分人数") or m.get("评分人数", ""),
                "导演": api.get("导演") or m.get("导演", ""),
                "主演": api.get("主演") or m.get("主演", ""),
                "类型": api.get("类型") or m.get("类型", ""),
                "制片国家": api.get("制片国家") or m.get("制片国家", ""),
                "语言": api.get("语言") or m.get("语言", ""),
                "片长": api.get("片长") or m.get("片长", ""),
                "上映日期": api.get("上映日期") or m.get("上映日期", ""),
                "年份": api.get("年份") or m.get("年份", ""),
                "原名": api.get("原名") or m.get("原名", ""),
                "又名": api.get("又名") or m.get("又名", ""),
                "短评": m.get("短评", ""),
                "简介": api.get("简介") or m.get("简介", ""),
                "评论数": api.get("评论数") or m.get("评论数", ""),
                "封面URL": api.get("封面URL", ""),
                "详情URL": m.get("详情URL", ""),
            }
            rows.append(normalize_row(row))

        with open(OUT_CSV, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(MOVIE_COLUMNS)
            w.writerows(rows)

    for start in range(0, total, BATCH):
        batch = ids[start : start + BATCH]
        bn = start // BATCH + 1
        print(f"\nBatch {bn}: {start + 1}-{min(start + BATCH, total)}")

        for i, sid in enumerate(batch):
            raw = fetch_movie_detail(sid, session=session, delay=False)
            if raw:
                results[sid] = extract_api_fields(raw)
                print(f"  [{i + 1:2d}] OK {raw.get('title', '')[:20]}")
            else:
                print(f"  [{i + 1:2d}] FAIL")
            time.sleep(random.uniform(2.0, 3.5))

        remaining = total - (start + BATCH)
        save_progress()
        if remaining > 0 and start + BATCH < total:
            print(f"  冷却 {COOLDOWN}s...")
            time.sleep(COOLDOWN)

    save_progress()

    print(f"\n{'=' * 50}")
    print(f"完成！API 成功 {len(results)}/{total}")
    print(f"输出: {OUT_CSV}")
    print(f"{'=' * 50}")


if __name__ == "__main__":
    main()
