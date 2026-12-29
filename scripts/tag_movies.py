"""为电影 CSV 自动生成"标签"列。

标签规则：
  - 评分 >= 9.0 → 经典电影
  - 评分 >= 8.5 → 高分电影
  - 8.0 <= 评分 < 8.5 → 热门电影
  - 类型中前几个主流类型直接作为标签
  - 按制片国家归类：华语 / 欧美 / 日韩

用法:
  # 给现有 movies_top250.csv 打标签，输出 movies_enriched.csv
  python scripts/tag_movies.py data/raw/movie/movies_top250.csv data/raw/movie/movies_enriched.csv

  # 给 TMDB 抓取结果打标签（覆盖原文件）
  python scripts/tag_movies.py data/raw/movie/movies_tmdb.csv data/raw/movie/movies_tmdb_tagged.csv
"""

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from core.utils import auto_tag


def main():
    if len(sys.argv) < 3:
        print("用法: python scripts/tag_movies.py <输入.csv> <输出.csv>")
        sys.exit(1)

    in_path = Path(sys.argv[1])
    out_path = Path(sys.argv[2])

    with open(in_path, encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        in_cols = reader.fieldnames or []
        rows = list(reader)
    print(f"读取 {len(rows)} 行, 列: {in_cols}")

    # 若已有标签列则复用，否则追加
    out_cols = list(in_cols)
    if "标签" not in out_cols:
        out_cols.append("标签")

    with open(out_path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(out_cols)
        for r in rows:
            rating = r.get("评分", "")
            genre = r.get("类型", "")
            country = r.get("制片国家", "")
            tag = auto_tag(rating, genre, country)
            row = [r.get(c, "") for c in in_cols]
            if "标签" in in_cols:
                # 覆盖旧标签
                idx = in_cols.index("标签")
                row[idx] = tag
            else:
                row.append(tag)
            w.writerow(row)

    print(f"写入 {len(rows)} 行 (含标签) → {out_path}")


if __name__ == "__main__":
    main()
