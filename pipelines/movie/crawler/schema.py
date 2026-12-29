"""
豆瓣爬虫标准数据 schema
========================
统一所有豆瓣相关爬虫的列名与字段顺序，避免 downstream 分析因缺列/列序不一致而失败。
"""

# 标准输出列（18 列），含封面 URL，供 analyze.py 的完整性判断使用
MOVIE_COLUMNS = [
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
]


def normalize_row(row: dict) -> list:
    """把 dict 按标准列顺序转成 list；缺失字段补空字符串。"""
    return [str(row.get(col, "")) for col in MOVIE_COLUMNS]


def year_info_to_parts(year_info: str) -> dict[str, str]:
    """解析豆瓣列表页 year_info 字符串，如 '1994 / 美国 / 剧情 犯罪'。

    返回 {"年份": "", "制片国家": "", "类型": ""}，容错处理缺字段或格式异常的情况。
    """
    result = {"年份": "", "制片国家": "", "类型": ""}
    if not year_info:
        return result

    parts = [p.strip() for p in year_info.split("/")]
    if len(parts) >= 1:
        result["年份"] = parts[0].strip()
    if len(parts) >= 2:
        result["制片国家"] = parts[1].strip()
    if len(parts) >= 3:
        # 类型通常以空格分隔，如 "剧情 犯罪"
        result["类型"] = " / ".join(parts[2].split())
    return result
