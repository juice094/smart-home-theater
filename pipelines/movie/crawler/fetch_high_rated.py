"""
从 discovered_ids.json 接入高分电影到 web
===============================================
1. 读取 discovered_ids.json，筛选评分 >= 8.5 的电影
2. 合并现有 data/raw/movie/movies_enriched.csv 中已存在的记录
3. 对缺失的电影调用豆瓣移动端 API 补全详情
4. 输出更新后的 data/raw/movie/movies_enriched.csv
5. 运行 pipelines/movie/analyzer/analyze.py 刷新 dashboard 数据
"""

import csv
import json
import random
import subprocess
import sys
import time
from pathlib import Path

# 支持直接运行脚本时导入 crawler 包
sys.path.insert(0, str(Path(__file__).parent.parent))

from crawler.douban_api import fetch_and_extract
from crawler.douban_parser import extract_subject_id
from crawler.schema import MOVIE_COLUMNS, normalize_row

PROJ_ROOT = Path(__file__).parent.parent.parent  # project root
IDS_JSON = PROJ_ROOT / "data" / "raw" / "movie" / "discovered_ids.json"
EXISTING_CSV = PROJ_ROOT / "data" / "raw" / "movie" / "movies_enriched.csv"
OUT_CSV = PROJ_ROOT / "data" / "raw" / "movie" / "movies_enriched.csv"
ANALYZE_SCRIPT = PROJ_ROOT / "pipelines" / "movie" / "analyzer" / "analyze.py"


def load_existing() -> dict[str, dict]:
    """读取已有 movies_enriched.csv，按 subject ID 索引。"""
    if not EXISTING_CSV.exists():
        return {}

    existing: dict[str, dict] = {}
    with open(EXISTING_CSV, encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            sid = extract_subject_id(row.get("详情URL", ""))
            if sid:
                existing[sid] = row
    return existing


def main():
    print("=" * 60)
    print("  接入高分电影到 web")
    print("=" * 60)

    if not IDS_JSON.exists():
        print(f"❌ 输入文件不存在: {IDS_JSON}")
        sys.exit(1)

    # 1. 读取 discovered_ids
    with open(IDS_JSON, encoding="utf-8") as f:
        discovered = json.load(f)

    high_rated = [m for m in discovered if float(m.get("rating", 0) or 0) >= 8.5]
    high_rated.sort(key=lambda x: float(x.get("rating", 0) or 0), reverse=True)
    print(f"\n discovered_ids.json: {len(discovered)} 部")
    print(f" 评分 >= 8.5: {len(high_rated)} 部")

    # 2. 读取已有数据
    existing = load_existing()
    print(f" 现有 movies_enriched.csv: {len(existing)} 部")

    # 3. 合并数据
    merged: dict[str, list] = {}

    # 先保留已有记录
    for sid, row in existing.items():
        merged[sid] = [row.get(col, "") for col in MOVIE_COLUMNS]

    # 再补充高分电影中缺失的
    to_fetch = [m for m in high_rated if m["id"] not in existing]
    print(f" 需要补全: {len(to_fetch)} 部")

    success = 0
    fail = 0
    for i, item in enumerate(to_fetch):
        sid = item["id"]
        api_data = fetch_and_extract(sid, delay=False)

        if api_data:
            row = {
                "片名": api_data.get("片名") or item.get("title", ""),
                "评分": api_data.get("评分") or str(item.get("rating", "")),
                "评分人数": api_data.get("评分人数", ""),
                "导演": api_data.get("导演", ""),
                "主演": api_data.get("主演", ""),
                "类型": api_data.get("类型", ""),
                "制片国家": api_data.get("制片国家", ""),
                "语言": api_data.get("语言", ""),
                "片长": api_data.get("片长", ""),
                "上映日期": api_data.get("上映日期", ""),
                "年份": api_data.get("年份", ""),
                "原名": api_data.get("原名", ""),
                "又名": api_data.get("又名", ""),
                "短评": "",
                "简介": api_data.get("简介", ""),
                "评论数": api_data.get("评论数", ""),
                "封面URL": api_data.get("封面URL", ""),
                "详情URL": f"https://movie.douban.com/subject/{sid}/",
            }
            merged[sid] = normalize_row(row)
            success += 1
            title = row["片名"] or item.get("title", "")
            print(f"  [{i + 1:3d}/{len(to_fetch)}] ✅ {title[:30]:30s} ⭐{row['评分']}")
        else:
            fail += 1
            print(f"  [{i + 1:3d}/{len(to_fetch)}] ❌ {item.get('title', '?')[:30]:30s} id={sid}")

        # 限速：每部间隔 1~2.5 秒，每 50 部冷却 30 秒
        time.sleep(random.uniform(1.0, 2.5))
        if (i + 1) % 50 == 0 and i + 1 < len(to_fetch):
            print("  --- 冷却 30s ---")
            time.sleep(30)

    # 4. 写入 CSV（按评分降序）
    rows = list(merged.values())
    rows.sort(key=lambda r: float(r[1]) if r[1] else 0, reverse=True)

    with open(OUT_CSV, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(MOVIE_COLUMNS)
        writer.writerows(rows)

    print(f"\n{'=' * 60}")
    print(f"  ✅ 写入 {OUT_CSV}")
    print(f"  总计: {len(rows)} 部 | 新增成功: {success} | 失败/跳过: {fail}")
    print(f"{'=' * 60}")

    # 5. 运行 analyze.py
    print("\n  正在刷新 web 分析数据...")
    result = subprocess.run(
        [sys.executable, str(ANALYZE_SCRIPT)],
        cwd=PROJ_ROOT,
        capture_output=True,
        text=True,
    )
    if result.stdout:
        print(result.stdout)
    if result.returncode == 0:
        print("\n  ✅ 分析数据已刷新")
    else:
        print("\n  ⚠️ analyze.py 执行失败")
        if result.stderr:
            print(result.stderr)


if __name__ == "__main__":
    main()
