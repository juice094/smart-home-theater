"""
数据加载与清洗。
"""

import re

import pandas as pd

from core import config as app_config

RAW_CSV = app_config.RAW_MOVIE_DIR / "movies_enriched.csv"


def load_and_clean() -> pd.DataFrame:
    """加载并清洗数据。"""
    df = pd.read_csv(RAW_CSV, encoding="utf-8-sig")
    print(f"  原始记录: {len(df)}")

    # 兼容旧 CSV（无标签列）
    if "标签" not in df.columns:
        df["标签"] = ""

    # 评分 → float
    df["评分"] = pd.to_numeric(df["评分"], errors="coerce")

    # 评分人数：去除「人评价」后缀
    df["评分人数_clean"] = (
        df["评分人数"].astype(str).str.replace("人评价", "", regex=False).str.strip()
    )
    df["评分人数_clean"] = (
        pd.to_numeric(df["评分人数_clean"], errors="coerce").fillna(0).astype(int)
    )

    # 评论数
    df["评论数_clean"] = pd.to_numeric(df["评论数"], errors="coerce").fillna(0).astype(int)

    # 年份
    df["年份_clean"] = pd.to_numeric(df["年份"], errors="coerce").fillna(0).astype(int)

    # 片长：提取分钟数
    df["片长_min"] = df["片长"].apply(_parse_duration)

    # 导演列表
    df["导演_list"] = df["导演"].apply(_split_slash)

    # 过滤有效评分
    df = df[df["评分"] > 0].copy()
    print(f"  有效评分记录: {len(df)}")

    return df


def _parse_duration(raw) -> int:
    if pd.isna(raw) or not str(raw).strip():
        return 0
    m = re.search(r"(\d+)\s*分钟", str(raw))
    if m:
        return int(m.group(1))
    m2 = re.search(r"(\d+)", str(raw))
    return int(m2.group(1)) if m2 else 0


def _split_slash(raw) -> list[str]:
    if pd.isna(raw) or not str(raw).strip():
        return []
    return [s.strip() for s in str(raw).split("/") if s.strip()]
