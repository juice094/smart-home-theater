"""合并豆瓣 enriched 数据与 TMDB discovered 数据。

策略：
  - 以 TMDB 数据为主体（海报稳定、元数据完整）。
  - 按 canonical_key（片名|年份|首位导演）去重。
  - 豆瓣数据用于补充 TMDB 缺少的字段：短评、评论数、评分人数等。
  - 输出为 data/raw/movie/movies_enriched.csv，随后可用 analyze.py 生成前端数据。

用法:
  python scripts/merge_datasets.py
"""

import csv
import re
import sys
from pathlib import Path

PROJ = Path(__file__).parent.parent
RAW_DIR = PROJ / "data" / "raw" / "movie"

sys.path.insert(0, str(PROJ))

from core.utils import auto_tag

DOUBAN_CSV = RAW_DIR / "movies_enriched.csv"
TMDB_CSV = RAW_DIR / "movies_discovered.csv"
OUT_CSV = RAW_DIR / "movies_enriched.csv"

# 与 analyze.py 输入对齐的标准列
OUTPUT_COLS = [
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


def _clean(s):
    return "" if s is None else str(s).strip()


def _first_director(director: str) -> str:
    return _clean(director).split("/")[0].strip()


def _canonical_key(title: str, year: str, director: str) -> str:
    """片名|年份|首位导演。"""
    title_clean = _clean(title).replace("|", " ")
    year_clean = ""
    if year:
        m = re.search(r"(\d{4})", _clean(year))
        if m:
            year_clean = m.group(1)
    return f"{title_clean}|{year_clean}|{_first_director(director)}"


def _read_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def _normalize_row(row: dict) -> dict:
    """把输入行映射到标准列。"""
    return {col: _clean(row.get(col, "")) for col in OUTPUT_COLS}


def main():
    print("=" * 60)
    print("  合并豆瓣 enriched + TMDB discovered")
    print("=" * 60)

    douban_rows = _read_csv(DOUBAN_CSV)
    tmdb_rows = _read_csv(TMDB_CSV)
    print(f"豆瓣源: {len(douban_rows)} 部")
    print(f"TMDB 源: {len(tmdb_rows)} 部")

    merged: dict[str, dict] = {}

    # 先放入 TMDB 数据（主体）
    for row in tmdb_rows:
        key = _canonical_key(
            row.get("片名", ""), row.get("年份", ""), row.get("导演", "")
        )
        if not key.startswith("|"):
            merged[key] = _normalize_row(row)

    # 再用豆瓣数据补充/合并
    for row in douban_rows:
        key = _canonical_key(
            row.get("片名", ""), row.get("年份", ""), row.get("导演", "")
        )
        if key.startswith("|"):
            continue

        normalized = _normalize_row(row)
        if key not in merged:
            merged[key] = normalized
            continue

        target = merged[key]
        # 豆瓣补充 TMDB 为空的字段
        for col in OUTPUT_COLS:
            if col == "标签":
                # 优先用 TMDB 已有的标签；豆瓣没有标签列
                continue
            old = target.get(col, "")
            new = normalized.get(col, "")
            if not old and new:
                target[col] = new

    # 确保每行都有标签
    for row in merged.values():
        if not row.get("标签"):
            row["标签"] = auto_tag(
                row.get("评分", ""),
                row.get("类型", ""),
                row.get("制片国家", ""),
            )

    print(f"合并去重后: {len(merged)} 部")

    # 写入（覆盖 movies_enriched.csv）
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    with open(OUT_CSV, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=OUTPUT_COLS)
        writer.writeheader()
        writer.writerows(merged.values())

    print(f"✅ 已写入 {OUT_CSV}")
    print("下一步: python pipelines/movie/analyzer/analyze.py")


if __name__ == "__main__":
    main()
