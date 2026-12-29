"""
豆瓣电影数据清洗与多维分析 (v2)
================================
输入：data/raw/movie/movies_enriched.csv（API 补充后的完整数据）
输出：web/data/ 下的分析数据集

分析维度：
  1. 评分分布统计
  2. 导演作品数 & 均分 Top30
  3. 制片国家分布
  4. 电影类型分布 & 类型均分
  5. 年份产量与均分趋势
  6. 评分-评论数相关性（散点图）
  7. 片长分布
  8. 语言分布
  9. 短评词频统计
  10. 综合电影清单
"""

import json
import os

# 导入 web 的 tokenizer，保证 pickle 加载时能找到函数定义
import sys
from pathlib import Path

import pandas as pd

PROJ_ROOT_FOR_IMPORT = Path(__file__).parent.parent.parent.parent
if str(PROJ_ROOT_FOR_IMPORT) not in sys.path:
    sys.path.insert(0, str(PROJ_ROOT_FOR_IMPORT))
from core import config as app_config
from pipelines.movie.analyzer.cleaners import load_and_clean
from pipelines.movie.analyzer.dimensions import analyze as analyze_dimensions
from pipelines.movie.analyzer.indexer import build_tfidf_index

# ---- 路径 ----
OUT_DIR = app_config.WEB_DATA_DIR
os.makedirs(OUT_DIR, exist_ok=True)


def main():
    print("=" * 60)
    print("  豆瓣电影数据清洗与多维分析 v2")
    print("=" * 60)

    print("\n[1/3] 加载 & 清洗数据 ...")
    df = load_and_clean()

    print("\n[2/3] 多维分析 ...")
    results = analyze_dimensions(df)
    for name, rdf in results.items():
        print(f"  📊 {name}: {len(rdf) if isinstance(rdf, pd.DataFrame) else 'report'} 条")

    print(f"\n[3/3] 输出到 {OUT_DIR}")
    for name, rdf in results.items():
        if not isinstance(rdf, pd.DataFrame):
            continue
        path = OUT_DIR / f"{name}.csv"
        rdf.to_csv(path, index=False, encoding="utf-8-sig")
        print(f"  ✅ {path.name} ({len(rdf)} rows)")

    # 统计摘要
    report = results.get("_missing_report", {})
    core_count = report.get("core_complete", 0)
    deep_count = report.get("deep_complete", 0)

    summary = {
        "指标": [
            "电影总数",
            "核心完整数",
            "深度完整数",
            "平均评分",
            "最高评分",
            "最低评分",
            "评分中位数",
            "评分标准差",
        ],
        "数值": [
            len(df),
            core_count,
            deep_count,
            round(df["评分"].mean(), 2),
            df["评分"].max(),
            df["评分"].min(),
            round(df["评分"].median(), 2),
            round(df["评分"].std(), 2),
        ],
    }
    pd.DataFrame(summary).to_csv(OUT_DIR / "summary_stats.csv", index=False, encoding="utf-8-sig")
    print("  ✅ summary_stats.csv")

    # 缺失字段明细报告
    missing_report = {
        "generated_at": pd.Timestamp.now().isoformat(),
        **report,
    }
    with open(OUT_DIR / "missing_fields_report.json", "w", encoding="utf-8") as f:
        json.dump(missing_report, f, ensure_ascii=False, indent=2)
    print("  ✅ missing_fields_report.json")

    # ---- RAG 检索索引（TF-IDF）----
    # ponytail: 当前用 TF-IDF 足够；数据量大时替换为 sentence-transformers。
    # 索引只基于核心完整的电影，保证检索质量。
    core_complete = results.get("movies_complete")
    if core_complete is not None and not core_complete.empty:
        build_tfidf_index(core_complete)

    print(f"\n{'=' * 60}")
    print("  分析完成！数据已就绪。")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    main()
