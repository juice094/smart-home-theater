"""
多维分析：评分、导演、国家、类型、年份、片长、语言、词云、电影清单。
"""

import re
from collections import Counter

import pandas as pd


def analyze(df: pd.DataFrame) -> dict[str, pd.DataFrame | dict]:
    """对清洗后的 DataFrame 做多维分析，返回结果字典。"""
    results: dict[str, pd.DataFrame | dict] = {}

    results["score_distribution"] = _analyze_score_distribution(df)
    results["director_stats"] = _analyze_director_stats(df)
    results["country_distribution"] = _analyze_country_distribution(df)
    results["genre_distribution"] = _analyze_genre_distribution(df)
    results["year_trend"] = _analyze_year_trend(df)
    results["rating_vs_comments"] = _analyze_rating_vs_comments(df)
    results["duration_distribution"] = _analyze_duration_distribution(df)
    results["language_distribution"] = _analyze_language_distribution(df)
    results["wordcloud"] = _analyze_wordcloud(df)

    # 综合清单与完整度报告
    clean, missing_report = _analyze_movie_lists(df)
    results["movies_top100"] = clean.head(100)
    results["movies_full"] = clean
    results["movies_complete"] = missing_report["core_complete_df"]
    results["movies_deep_complete"] = missing_report["deep_complete_df"]
    results["_missing_report"] = {
        "total_movies": missing_report["total_movies"],
        "core_complete": missing_report["core_complete"],
        "deep_complete": missing_report["deep_complete"],
        "missing_field_counts": missing_report["missing_field_counts"],
    }

    return results


def _analyze_score_distribution(df: pd.DataFrame) -> pd.DataFrame:
    bins = [0, 8.0, 8.5, 8.7, 8.9, 9.1, 9.3, 9.5, 10.0]
    labels = ["<8.0", "8.0-8.5", "8.5-8.7", "8.7-8.9", "8.9-9.1", "9.1-9.3", "9.3-9.5", "9.5-10.0"]
    score_dist = pd.cut(df["评分"], bins=bins, labels=labels, right=False)
    score_counts = score_dist.value_counts().sort_index().reset_index()
    score_counts.columns = ["评分区间", "数量"]
    return score_counts


def _analyze_director_stats(df: pd.DataFrame) -> pd.DataFrame:
    director_rows = []
    for _, row in df.iterrows():
        for d in row["导演_list"]:
            if d:
                director_rows.append({"导演": d, "评分": row["评分"], "片名": row["片名"]})
    dir_df = pd.DataFrame(director_rows)
    if not dir_df.empty:
        dir_stats = (
            dir_df.groupby("导演")
            .agg(作品数=("片名", "count"), 平均评分=("评分", "mean"))
            .sort_values("作品数", ascending=False)
            .head(30)
            .reset_index()
        )
        dir_stats["平均评分"] = dir_stats["平均评分"].round(2)
    else:
        dir_stats = pd.DataFrame(columns=["导演", "作品数", "平均评分"])
    return dir_stats


def _analyze_country_distribution(df: pd.DataFrame) -> pd.DataFrame:
    country_counter = Counter()
    for raw in df["制片国家"].dropna():
        for c in str(raw).split("/"):
            c = c.strip()
            if c:
                country_counter[c] += 1
    return pd.DataFrame(country_counter.most_common(25), columns=["国家", "数量"])


def _analyze_genre_distribution(df: pd.DataFrame) -> pd.DataFrame:
    genre_whitelist = {
        "剧情",
        "喜剧",
        "动作",
        "爱情",
        "科幻",
        "悬疑",
        "惊悚",
        "恐怖",
        "犯罪",
        "同性",
        "灾难",
        "动画",
        "奇幻",
        "冒险",
        "战争",
        "历史",
        "音乐",
        "歌舞",
        "传记",
        "家庭",
        "儿童",
        "西部",
        "武侠",
        "古装",
        "运动",
        "纪录片",
        "短片",
        "黑色电影",
        "情色",
        "戏曲",
        "脱口秀",
        "真人秀",
        "鬼怪",
    }
    genre_counter = Counter()
    genre_score_sum = Counter()
    genre_score_cnt = Counter()
    for _, row in df.iterrows():
        for g in str(row.get("类型", "")).split("/"):
            g = g.strip()
            if g and g in genre_whitelist:
                genre_counter[g] += 1
                if pd.notna(row["评分"]):
                    genre_score_sum[g] += row["评分"]
                    genre_score_cnt[g] += 1
    return pd.DataFrame(
        [
            (
                g,
                genre_counter[g],
                round(genre_score_sum[g] / genre_score_cnt[g], 2) if genre_score_cnt[g] else 0,
            )
            for g, _ in genre_counter.most_common(20)
        ],
        columns=["类型", "数量", "平均评分"],
    )


def _analyze_year_trend(df: pd.DataFrame) -> pd.DataFrame:
    year_data = df[df["年份_clean"] > 1900].copy()
    year_stats = (
        year_data.groupby("年份_clean")
        .agg(数量=("片名", "count"), 平均评分=("评分", "mean"))
        .sort_index()
        .reset_index()
    )
    year_stats.columns = ["年份", "数量", "平均评分"]
    year_stats["年份"] = year_stats["年份"].astype(int)
    year_stats["平均评分"] = year_stats["平均评分"].round(2)
    return year_stats


def _analyze_rating_vs_comments(df: pd.DataFrame) -> pd.DataFrame:
    scatter_df = df[df["评论数_clean"] > 0][["片名", "评分", "评论数_clean"]].copy()
    scatter_df.columns = ["片名", "评分", "评论数"]
    return scatter_df


def _analyze_duration_distribution(df: pd.DataFrame) -> pd.DataFrame:
    dur_df = df[df["片长_min"] > 0][["片名", "片长_min", "评分"]].copy()
    dur_df.columns = ["片名", "片长", "评分"]
    return dur_df


def _analyze_language_distribution(df: pd.DataFrame) -> pd.DataFrame:
    lang_counter = Counter()
    for raw in df["语言"].dropna():
        for lang in str(raw).split("/"):
            lang = lang.strip()
            if lang:
                lang_counter[lang] += 1
    return pd.DataFrame(lang_counter.most_common(15), columns=["语言", "数量"])


def _analyze_wordcloud(df: pd.DataFrame) -> pd.DataFrame:
    # ponytail: 原始短评字段覆盖率仅约 35%，合并简介后词云素材更充分；
    # 未引入 jieba，使用 2-4 字中文字符片段 + 扩展停用词表做最小可行分词。
    texts = []
    for _, row in df.iterrows():
        texts.append(str(row.get("短评", "") or ""))
        texts.append(str(row.get("简介", "") or ""))
    word_counter = Counter()
    for t in texts:
        words = re.findall(r"[一-鿿]{2,4}", t)
        word_counter.update(words)
    stopwords = {
        "一个",
        "一部",
        "这是",
        "在这",
        "我们",
        "他们",
        "什么",
        "可以",
        "没有",
        "不是",
        "就是",
        "还是",
        "这个",
        "那个",
        "一种",
        "一样",
        "不会",
        "不能",
        "不要",
        "只是",
        "已经",
        "因为",
        "但是",
        "然而",
        "所以",
        "如果",
        "虽然",
        "不过",
        "并且",
        "而且",
        "或者",
        "自己",
        "如此",
        "那样",
        "这么",
        "只有",
        "只要",
        "一直",
        "一起",
        "一场",
        "开始",
        "之后",
        "后来",
        "最后",
        "最终",
        "为了",
        "通过",
        "随着",
        "此时",
        "同时",
        "于是",
        "之下",
        "身上",
        "面前",
        "心中",
        "眼前",
        "本片",
        "本片根据",
        "故事",
        "电影",
        "影片",
        "片中",
        "片中的",
        "的生活",
        "的帮助下",
        "的同时",
    }
    for sw in stopwords:
        word_counter.pop(sw, None)
    return pd.DataFrame(
        [(w, c) for w, c in word_counter.most_common(80) if c >= 2],
        columns=["关键词", "频率"],
    )


def _analyze_movie_lists(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    output_cols = [
        "片名",
        "评分",
        "评分人数_clean",
        "导演",
        "主演",
        "类型",
        "制片国家",
        "语言",
        "片长",
        "上映日期",
        "年份_clean",
        "原名",
        "又名",
        "短评",
        "简介",
        "评论数_clean",
        "封面URL",
        "详情URL",
        "标签",
    ]
    clean = df[output_cols].copy()
    clean.columns = [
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

    def _not_blank(s: pd.Series) -> pd.Series:
        return s.notna() & s.astype(str).str.strip().ne("")

    core_complete_mask = (
        clean["评分"].notna()
        & (clean["评分"].astype(float) > 0)
        & _not_blank(clean["导演"])
        & _not_blank(clean["类型"])
        & _not_blank(clean["年份"])
    )
    clean["核心完整"] = core_complete_mask

    deep_complete_mask = (
        core_complete_mask
        & _not_blank(clean["语言"])
        & _not_blank(clean["片长"])
        & _not_blank(clean["上映日期"])
        & _not_blank(clean["简介"])
        & _not_blank(clean["封面URL"])
    )
    clean["深度完整"] = deep_complete_mask

    core_complete = clean[core_complete_mask].copy()

    field_cols = ["主演", "制片国家", "语言", "片长", "上映日期", "简介", "封面URL"]
    missing_counts = {
        col: int((clean[col].isna() | clean[col].astype(str).str.strip().eq("")).sum())
        for col in field_cols
    }

    return clean, {
        "total_movies": len(clean),
        "core_complete": len(core_complete),
        "deep_complete": len(clean[deep_complete_mask]),
        "core_complete_df": core_complete,
        "deep_complete_df": clean[deep_complete_mask].copy(),
        "missing_field_counts": missing_counts,
    }
