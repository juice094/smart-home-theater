"""
轻量接入高分电影（不再写入占位空行）
====================================
1. 从 discovered_ids.json 筛选评分 >= 8.5 的电影
2. 合并现有 data/raw/movie/movies_enriched.csv 中的完整记录
3. 未在现有数据中的高分 ID 写入 data/pending_ids.json，供后续 batch_enrich.py 补全
4. 输出到 data/raw/movie/movies_enriched.csv
5. 运行 pipelines/movie/analyzer/analyze.py 刷新 dashboard 数据
"""

import csv
import json
import subprocess
import sys
from pathlib import Path

# 支持直接运行脚本时导入 crawler 包
sys.path.insert(0, str(Path(__file__).parent.parent))

from crawler.douban_parser import extract_subject_id
from crawler.schema import MOVIE_COLUMNS

PROJ_ROOT = Path(__file__).parent.parent.parent  # project root
IDS_JSON = PROJ_ROOT / "data" / "raw" / "movie" / "discovered_ids.json"
EXISTING_CSV = PROJ_ROOT / "data" / "raw" / "movie" / "movies_enriched.csv"
OUT_CSV = PROJ_ROOT / "data" / "raw" / "movie" / "movies_enriched.csv"
PENDING_JSON = PROJ_ROOT / "data" / "raw" / "movie" / "pending_ids.json"
ANALYZE_SCRIPT = PROJ_ROOT / "pipelines" / "movie" / "analyzer" / "analyze.py"


def load_existing() -> dict[str, dict]:
    if not EXISTING_CSV.exists():
        return {}
    existing = {}
    with open(EXISTING_CSV, encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            url = row.get("详情URL", "")
            sid = extract_subject_id(url)
            if sid:
                existing[sid] = row
    return existing


def is_meaningful_record(row: dict) -> bool:
    """判断一条记录是否至少包含核心字段，而非占位空行。"""
    return bool(
        row.get("导演", "").strip() and row.get("类型", "").strip() and row.get("简介", "").strip()
    )


def main():
    print("=" * 60)
    print("  轻量接入高分电影（不再写入占位空行）")
    print("=" * 60)

    if not IDS_JSON.exists():
        print(f"❌ 输入文件不存在: {IDS_JSON}")
        sys.exit(1)

    with open(IDS_JSON, encoding="utf-8") as f:
        discovered = json.load(f)

    high_rated = [m for m in discovered if float(m.get("rating", 0) or 0) >= 8.5]
    high_rated.sort(key=lambda x: float(x.get("rating", 0) or 0), reverse=True)
    print(f"\n discovered_ids.json: {len(discovered)} 部")
    print(f" 评分 >= 8.5: {len(high_rated)} 部")

    existing = load_existing()
    meaningful_existing = {sid: row for sid, row in existing.items() if is_meaningful_record(row)}
    print(f" 现有完整数据: {len(meaningful_existing)} 部")

    merged_rows: list[list] = []
    pending: list[dict] = []

    for item in high_rated:
        sid = item["id"]
        if sid in meaningful_existing:
            row = meaningful_existing[sid]
            merged_rows.append([row.get(col, "") for col in MOVIE_COLUMNS])
        else:
            pending.append(item)

    # 按评分降序排列
    merged_rows.sort(key=lambda r: float(r[1]) if r[1] else 0, reverse=True)

    with open(OUT_CSV, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(MOVIE_COLUMNS)
        writer.writerows(merged_rows)

    with open(PENDING_JSON, "w", encoding="utf-8") as f:
        json.dump(pending, f, ensure_ascii=False, indent=2)

    print(f"\n{'=' * 60}")
    print(f"  ✅ 写入 {OUT_CSV}")
    print(f"  总计完整记录: {len(merged_rows)} 部")
    print(f"  待补全 ID: {len(pending)} 部 → {PENDING_JSON}")
    print(f"{'=' * 60}")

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
