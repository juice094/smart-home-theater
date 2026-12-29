"""
豆瓣 Top250 列表页解析
======================
统一解析 `https://movie.douban.com/top250?start={start}` 的 HTML，返回结构化 dict。
"""

import re

from bs4 import BeautifulSoup


def parse_top250_list(html: str) -> list[dict[str, str]]:
    """解析豆瓣 Top250 列表页 HTML。

    返回每个电影的基础信息 dict，字段名与 crawler.schema.MOVIE_COLUMNS 不完全一致，
    下游需映射为 schema 标准字段：
      - title   → 片名
      - rating  → 评分
      - votes   → 评分人数
      - director→ 导演
      - cast    → 主演
      - year_info → 解析为 年份/制片国家/类型
      - quote   → 短评
      - url     → 详情URL
      - id      → 豆瓣 subject id
      - cover_url → 封面URL
    """
    soup = BeautifulSoup(html, "lxml")
    grid = soup.find("ol", class_="grid_view")
    if grid is None:
        return []

    movies: list[dict[str, str]] = []
    for li in grid.find_all("li"):
        info = li.find("div", class_="info")
        if info is None:
            continue

        m: dict[str, str] = {}

        # 封面 URL（列表页海报图）
        pic_div = li.find("div", class_="pic")
        if pic_div:
            img = pic_div.find("img")
            url = img.get("src", "") if img else ""
            # 豆瓣对 .jpg 直链风控较严，.webp 兼容性更好
            m["cover_url"] = url.replace(".jpg", ".webp") if url else ""
        else:
            m["cover_url"] = ""

        # 片名 + 链接 + subject id
        hd = info.find("div", class_="hd")
        if hd:
            title_span = hd.find("span", class_="title")
            m["title"] = title_span.get_text(strip=True) if title_span else ""
            link = hd.find("a")
            href = link.get("href", "") if link else ""
            m["url"] = href
            mid = re.search(r"/subject/(\d+)/", href)
            m["id"] = mid.group(1) if mid else ""
        else:
            m["title"] = m["url"] = m["id"] = ""

        # 评分、人数、导演、主演、年份/国家/类型
        bd = info.find("div", class_="bd")
        if bd:
            rn = bd.find("span", class_="rating_num")
            m["rating"] = rn.get_text(strip=True) if rn else ""

            votes_span = None
            for span in bd.find_all("span"):
                text = span.get_text(strip=True)
                if "人评价" in text:
                    votes_span = span
                    break
            m["votes"] = votes_span.get_text(strip=True) if votes_span else ""

            content_ps = [p for p in bd.find_all("p") if "quote" not in (p.get("class") or [])]
            if content_ps:
                p_tag = content_ps[0]
                br = p_tag.find("br")
                before_br = (
                    br.previous_sibling.strip()
                    if br and br.previous_sibling
                    else p_tag.get_text(" ", strip=True)
                )
                after_br = br.next_sibling.strip() if br and br.next_sibling else ""

                dm = re.search(r"导演:\s*(.*?)(?:\s+主(?:演:|\.{3})|$)", before_br)
                m["director"] = dm.group(1).strip() if dm else ""

                cm = re.search(r"主演:\s*(.*)", before_br)
                m["cast"] = cm.group(1).strip() if cm else ""

                m["year_info"] = after_br
            else:
                m["director"] = m["cast"] = m["year_info"] = ""
        else:
            m["rating"] = m["votes"] = m["director"] = m["cast"] = m["year_info"] = ""

        # 短评
        q = info.find("p", class_="quote")
        m["quote"] = q.get_text(strip=True) if q else ""

        movies.append(m)

    return movies


def extract_subject_id(url: str) -> str | None:
    """从豆瓣电影详情 URL 中提取 subject id。"""
    if not url:
        return None
    m = re.search(r"/subject/(\d+)/?", url)
    return m.group(1) if m else None
