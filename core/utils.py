"""
通用工具函数
"""


def truncate(text, max_len: int = 80) -> str:
    """截断文本并加省略号。"""
    if not text:
        return ""
    return text if len(text) <= max_len else text[:max_len] + "…"


def format_number(n) -> str:
    """格式化数字，支持千分位。"""
    try:
        return f"{int(n):,}"
    except (ValueError, TypeError):
        return str(n)


def escape_html(s) -> str:
    """转义 HTML 特殊字符。"""
    if s is None:
        return ""
    return (
        str(s)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&#x27;")
    )


def escape_js(s) -> str:
    """转义 JS 字符串。"""
    if s is None:
        return ""
    return str(s).replace("\\", "\\\\").replace("'", "\\'").replace('"', '\\"')


def auto_tag(rating_str: str, genre_str: str, country_str: str) -> str:
    """按评分/类型/国家自动打标签。

    规则：
      - 评分 >= 9.0 → 经典电影
      - 评分 >= 8.5 → 高分电影
      - 8.0 <= 评分 < 8.5 → 热门电影
      - 主流类型直接作为标签
      - 按制片国家归类：华语 / 欧美 / 日韩
    """
    try:
        rating = float(rating_str)
    except (ValueError, TypeError):
        return ""
    tags = []
    if rating >= 9.0:
        tags.append("经典电影")
    if rating >= 8.5:
        tags.append("高分电影")
    if 8.0 <= rating < 8.5:
        tags.append("热门电影")
    if genre_str:
        for g in genre_str.split("/"):
            g = g.strip()
            if g in {
                "剧情",
                "喜剧",
                "动作",
                "爱情",
                "科幻",
                "悬疑",
                "恐怖",
                "动画",
                "纪录片",
                "战争",
                "犯罪",
                "奇幻",
                "冒险",
            }:
                tags.append(g)
    if country_str:
        first = country_str.split("/")[0].strip()
        if first in ("中国大陆", "中国香港", "中国台湾"):
            tags.append("华语电影")
        elif first in ("美国", "英国", "加拿大", "澳大利亚"):
            tags.append("欧美电影")
        elif first in ("日本", "韩国"):
            tags.append("日韩电影")
    return " / ".join(tags)
