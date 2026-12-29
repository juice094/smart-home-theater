"""
AI Prompt 构建与共享工具

本模块与 AI 运行模式无关：mock 和 production 都使用相同的 prompt 构造逻辑，
保证团队调试时看到的输入结构与真实运行一致。
"""

import json
import logging

from core.utils import truncate
from web import rag_engine
from web.services.movies import build_dashboard_summary, load_csv
from web.services.user import update_user_profile

logger = logging.getLogger(__name__)


# ============================================================
# 个性化推荐
# ============================================================


def build_recommend_prompt(
    movies: list[dict], saved_titles: list[str], prefs: dict, extra: str
) -> str:
    """为 AI 个性化推荐构造提示词。"""
    movie_summaries = []
    for m in movies:
        movie_summaries.append(
            f"《{m['片名']}》 评分{m.get('评分', '?')}/10 | "
            f"类型:{m.get('类型', '?')} | 国家:{m.get('制片国家', '?')} | "
            f"年份:{m.get('年份', '?')} | 导演:{m.get('导演', '?')} | "
            f"片长:{m.get('片长', '?')} | 简介:{truncate(m.get('简介', ''), 80)}"
        )

    summary = build_dashboard_summary(movies)
    top_genres = summary.get("genre_counts", [])[:8]
    top_countries = summary.get("country_counts", [])[:8]

    family_mode = prefs.get("family_mode", "false") == "true"
    excluded = prefs.get("excluded_genres", "")

    return f"""你是一位智能家庭影院的 AI 选片助手，帮助家庭成员选择今晚观看的电影。

## 片库概况
- 共 {summary['total_movies']} 部电影（豆瓣 Top250 高分精选）
- 平均评分: {summary['avg_rating']}/10
- 热门类型: {", ".join(f"{g['name']}({g['count']})" for g in top_genres)}
- 主要国家: {", ".join(f"{c['name']}({c['count']})" for c in top_countries)}

## 用户信息
- 收藏影片: {", ".join(saved_titles) if saved_titles else "（暂无收藏）"}
- 家庭模式: {"开启（排除类型: " + excluded + "）" if family_mode else "关闭"}
- 额外偏好: {extra or "无"}

## 片库列表
{chr(10).join(movie_summaries[:100])}

## 任务要求
请基于以上信息，为该家庭推荐 5 部今晚适合观看的电影。
对每部推荐给出：
1. 片名和评分
2. 推荐理由（1-2 句，结合用户偏好和电影特点）
3. 适合场景标签（如：全家共赏、情侣时光、独自品味、周末大片等）

格式使用 Markdown，总字数 500-800 字。
若用户收藏夹为空，则根据片库整体质量和多样性进行推荐。"""


# ============================================================
# RAG 模糊找片
# ============================================================


def build_smart_recommend_prompt(
    query: str, candidates: list[dict], top_k: int, profile: dict
) -> str:
    """为 RAG 模糊找片构造提示词。"""
    candidates_text = rag_engine.format_candidates(candidates)
    return f"""你是一位擅长理解模糊需求的电影推荐助手。

## 用户当前描述
"{query}"

## 用户画像（可能为空）
{json.dumps(profile, ensure_ascii=False, indent=2)}

## 候选电影（已从片库中按相关性初筛）
{candidates_text}

## 任务
1. 只能从上面的「候选电影」列表中挑选推荐，禁止推荐列表之外的影片。
2. 对每部推荐给出：片名、评分、一句话推荐理由、匹配点标签（如：治愈、悬疑、成长、雨天适配）。
3. 推荐理由必须真实反映该候选电影与用户查询之间的关联，禁止编造不存在的情节、演员或导演关联。
4. 如果候选电影中没有任何一部与用户描述直接相关，请明确说明「片库中未找到直接匹配的电影」，然后可基于用户画像给出 1-2 部风格相近的备选，并标注「这是根据你过往偏好给出的延伸推荐」。
5. 如果用户描述非常模糊，先简要解释你理解的TA想看什么，再给出推荐。
6. 使用 Markdown 格式输出推荐正文。

## 画像更新
输出正文结束后，另起一段用 ```json 包裹对用户画像的更新建议，字段可选：
- summary: 用户偏好一句话摘要
- liked_genres: 喜欢的类型列表
- liked_directors: 喜欢的导演列表
- liked_actors: 喜欢的演员列表
- moods: 偏好氛围/场景列表
- disliked_genres: 不喜欢的类型列表

如果某字段无需更新，不要包含它。"""


def extract_profile_updates(text: str) -> None:
    """从 LLM 输出末尾提取 ```json 画像更新块并合并。"""
    start_marker = "```json"
    end_marker = "```"
    last_start = text.rfind(start_marker)
    if last_start == -1:
        return
    json_start = last_start + len(start_marker)
    json_end = text.find(end_marker, json_start)
    if json_end == -1:
        return
    json_str = text[json_start:json_end].strip()
    try:
        updates = json.loads(json_str)
        if isinstance(updates, dict) and updates:
            update_user_profile(updates)
    except json.JSONDecodeError:
        pass


# ============================================================
# AI 简报
# ============================================================


def build_briefing_prompt(top_n: int = 100) -> str:
    """为 AI 影评简报构造提示词。"""
    movies = load_csv("movies_top100") or load_csv("movies_full")
    sample = movies[:top_n]
    summary = build_dashboard_summary(sample)

    ratings = [float(m.get("评分", 0) or 0) for m in sample if float(m.get("评分", 0) or 0) > 0]
    top_countries = summary.get("country_counts", [])[:10]
    top_genres = summary.get("genre_counts", [])[:10]
    top_years = summary.get("year_distribution", [])[:10]

    movie_list = "\n".join(
        f"{i + 1}. 《{m['片名']}》 评分{m.get('评分', '?')} | {m.get('制片国家', '?')} | {m.get('类型', '?')} | {m.get('年份', '?')}"
        for i, m in enumerate(sample[:100])
    )

    return f"""你是一位资深的电影数据分析师。请基于以下豆瓣 Top250 电影前 {len(sample)} 名的数据，撰写一份专业的影评分析简报。

## 数据统计摘要
- 样本数量：{summary['total_movies']} 部
- 平均评分：{summary['avg_rating']}
- 评分范围：{min(ratings) if ratings else 0} ~ {max(ratings) if ratings else 0}

### 制片国家 Top10
{chr(10).join(f"- {c['name']}: {c['count']} 部" for c in top_countries)}

### 电影类型 Top10
{chr(10).join(f"- {g['name']}: {g['count']} 部" for g in top_genres)}

### 高产量年份 Top10
{chr(10).join(f"- {y['name']} 年: {y['count']} 部" for y in top_years)}

## 电影列表
{movie_list}

## 分析要求
请从以下维度进行深入分析：
1. **总体评价**：整体质量水平和特点
2. **国家/地区分析**：哪些国家在高质量电影产出上占据主导地位？
3. **类型分析**：哪些电影类型最受欢迎？
4. **时间趋势**：年代分布特征
5. **推荐策略建议**：为家庭影院推荐算法提供 3-5 条具体建议
6. **精选片单**：推荐 10 部必看影片并简述理由

使用中文撰写，Markdown 格式，800-1500 字。"""


# ============================================================
# 数据大屏 AI 解读
# ============================================================


def build_dashboard_insight_prompt(data: dict) -> str:
    """为数据大屏当前筛选结果构造 AI 解读提示词。"""
    top_genres = data.get("genre_counts", [])[:10]
    top_countries = data.get("country_counts", [])[:10]
    top_directors = data.get("director_counts", [])[:10]
    top_actors = data.get("actor_counts", [])[:10]
    top_rated = data.get("top_rated", [])[:10]
    rating_distribution = data.get("rating_distribution", [])
    year_rating = data.get("year_rating", [])[-10:]  # 近 10 个有数据的年份

    top_rated_text = "\n".join(
        f"{i + 1}. 《{m.get('title', '未知')}》 {m.get('rating', '?')}/10"
        for i, m in enumerate(top_rated)
    )

    return f"""你是一位资深的电影数据分析师。请基于以下数据大屏聚合结果，为用户撰写一份简洁、有洞察的数据解读。

## 数据概览
- 样本数量：{data.get('total_movies', 0)} 部
- 平均评分：{data.get('avg_rating', 0)}/10
- 高分影片（≥8.5）：{data.get('high_rated_count', 0)} 部
- 覆盖国家/地区：{data.get('total_countries', 0)} 个
- 覆盖导演：{data.get('total_directors', 0)} 位
- 覆盖演员：{data.get('total_actors', 0)} 位

## 评分分布
{chr(10).join(f"- {d.get('name', '?')}: {d.get('value', 0)} 部" for d in rating_distribution)}

## 类型 Top10
{chr(10).join(f"- {g.get('name', '?')}: {g.get('count', 0)} 部" for g in top_genres)}

## 国家/地区 Top10
{chr(10).join(f"- {c.get('name', '?')}: {c.get('count', 0)} 部" for c in top_countries)}

## 导演作品数 Top10
{chr(10).join(f"- {d.get('name', '?')}: {d.get('count', 0)} 部" for d in top_directors)}

## 演员出镜 Top10
{chr(10).join(f"- {a.get('name', '?')}: {a.get('count', 0)} 部" for a in top_actors)}

## 年份趋势（最近 10 个有数据年份）
{chr(10).join(f"- {y.get('name', '?')} 年: {y.get('count', 0)} 部，均分 {y.get('avg', 0)}" for y in year_rating)}

## 高分影片 Top10
{top_rated_text}

## 输出要求
请用中文 Markdown 格式输出：
1. **一句话总结**：这组数据最突出的特点是什么？
2. **类型洞察**：热门类型和潜在冷门佳片方向。
3. **国家/地区洞察**：哪些地区主导，是否有值得挖掘的地域特色。
4. **导演/演员洞察**：高产或高质的创作者有哪些。
5. **观影建议**：基于这些数据，给用户 3-5 条今晚看片的具体建议。

总字数 400-800 字，结构清晰、言之有物。"""


# ============================================================
# 单部影片深度洞察
# ============================================================


def find_movie_by_id_or_title(movies: list[dict], movie_id=None, title=None) -> dict | None:
    """根据 id 或片名查找电影。"""
    if movie_id is not None:
        try:
            idx = int(movie_id)
            if 0 <= idx < len(movies):
                return movies[idx]
        except (ValueError, TypeError):
            return None
    if title:
        title_lower = str(title).strip().lower()
        for m in movies:
            if str(m.get("片名", "")).strip().lower() == title_lower:
                return m
    return None


def build_movie_insight_prompt(movie: dict, movies: list[dict]) -> str:
    """为单部影片构造深度洞察提示词。"""
    title = movie.get("片名", "未知")
    rating = movie.get("评分", "?")
    genre = movie.get("类型", "?")
    year = movie.get("年份", "?")
    director = movie.get("导演", "?")
    actors = movie.get("主演", movie.get("演员", "?"))
    duration = movie.get("片长", "?")
    country = movie.get("制片国家", "?")
    intro = movie.get("简介", "暂无简介")

    primary_genre = (genre or "").split("/")[0].strip()
    candidates = []
    if primary_genre:
        for m in movies:
            if m.get("_id") == movie.get("_id"):
                continue
            if primary_genre in (m.get("类型") or ""):
                candidates.append(m)
    candidates.sort(key=lambda m: float(m.get("评分", 0) or 0), reverse=True)
    candidates = candidates[:15]

    candidate_lines = [
        f"- 《{m.get('片名', '未知')}》 评分{m.get('评分', '?')} | {m.get('年份', '?')} | {m.get('类型', '?')} | 导演：{m.get('导演', '?')}"
        for m in candidates
    ]
    candidates_text = "\n".join(candidate_lines) if candidate_lines else "（片库中暂无同类型候选）"

    return f"""你是一位资深的电影解读助手。请为以下影片撰写一份 Markdown 形式的深度观影洞察。

## 目标影片
- 片名：《{title}》
- 评分：{rating}/10
- 类型：{genre}
- 年份：{year}
- 导演：{director}
- 演员：{actors}
- 片长：{duration}
- 制片国家：{country}
- 简介：{intro}

## 同类型候选片库（请仅从中挑选 2-3 部作为同类型推荐）
{candidates_text}

## 输出要求
请用中文 Markdown 格式输出以下内容：
1. 一句话总结
2. 适合谁看（人群/场景标签）
3. 看点/亮点
4. 同类型片库推荐 2-3 部（必须只能从上面的候选片库中挑选，并简述推荐理由）

总字数 400-700 字，结构清晰、言之有物。"""
