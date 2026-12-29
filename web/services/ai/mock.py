"""
AI Mock 实现：团队调试模式，不调用真实 LLM。

用于无 API key、无网络、或保护核心 prompt/账号逻辑时，
让前后端 AI 接口仍可正常跑通并返回可读的模拟流式输出。
"""

import json
import logging
import time
from collections.abc import Iterable

from web.services.ai import prompts

logger = logging.getLogger(__name__)


# ============================================================
# SSE 工具（与 production 保持相同行为，便于测试）
# ============================================================


def _stream_sse(chunks) -> Iterable[str]:
    """把 OpenAI 流式响应转换为 SSE 格式。"""
    full = ""
    for chunk in chunks:
        if chunk.choices[0].delta.content:
            text = chunk.choices[0].delta.content
            full += text
            yield f"data: {json.dumps({'content': text, 'full': full}, ensure_ascii=False)}\n\n"
    yield f"data: {json.dumps({'done': True, 'full': full}, ensure_ascii=False)}\n\n"


def _stream_text(text: str, chunk_size: int = 8) -> Iterable[str]:
    """把一段文本切成 SSE 流返回。"""
    full = ""
    for i in range(0, len(text), chunk_size):
        chunk = text[i : i + chunk_size]
        full += chunk
        yield f"data: {json.dumps({'content': chunk, 'full': full}, ensure_ascii=False)}\n\n"
        # 模拟网络延迟，让前端能看到流式效果
        time.sleep(0.01)
    yield f"data: {json.dumps({'done': True, 'full': full}, ensure_ascii=False)}\n\n"


# ============================================================
# 个性化推荐
# ============================================================


def stream_recommend(prompt: str, provider: dict | None = None) -> Iterable[str]:
    """AI 个性化推荐 SSE 流（mock）。"""
    logger.debug("[mock] stream_recommend called")
    text = """## 今晚推荐片单

1. **《肖申克的救赎》** 评分 9.7/10
   - 推荐理由：影史经典，适合家庭共同品味希望与自由的主题。
   - 场景标签：全家共赏、周末大片

2. **《霸王别姬》** 评分 9.6/10
   - 推荐理由：华语电影巅峰，戏剧与现实交织，适合安静观赏。
   - 场景标签：独自品味、经典重看

3. **《阿甘正传》** 评分 9.5/10
   - 推荐理由：温暖励志，节奏舒缓，各年龄段都能获得共鸣。
   - 场景标签：全家共赏、雨天适配

4. **《千与千寻》** 评分 9.4/10
   - 推荐理由：宫崎骏代表作，想象力丰富，家庭观影零压力。
   - 场景标签：亲子时光、治愈系

5. **《盗梦空间》** 评分 9.3/10
   - 推荐理由：烧脑科幻，适合喜欢动脑筋的观众夜晚沉浸。
   - 场景标签：情侣时光、烧脑之夜

> 以上为模拟推荐，仅供界面调试使用。"""
    yield from _stream_text(text)


# ============================================================
# RAG 模糊找片
# ============================================================


def stream_smart_recommend(prompt: str, provider: dict | None = None) -> Iterable[str]:
    """RAG 模糊找片 SSE 流（mock）。"""
    logger.debug("[mock] stream_smart_recommend called")
    text = """## 为你找到的影片

你描述的“适合下雨天看、节奏舒缓”让我想到治愈系与文艺片，
以下是从候选中精选的 5 部：

1. **《海街日记》** 评分 8.8/10
   - 一句话推荐：四姐妹的温馨日常，雨声与画面完美融合。
   - 匹配点标签：治愈、雨天适配、姐妹情

2. **《小森林 夏秋篇》** 评分 9.0/10
   - 一句话推荐：田园慢节奏，食物与自然带来宁静。
   - 匹配点标签：治愈、慢节奏、美食

3. **《比海更深》** 评分 8.8/10
   - 一句话推荐：是枝裕和式的家庭日常，雨夜氛围感极强。
   - 匹配点标签：文艺、雨天适配、家庭

4. **《情书》** 评分 8.9/10
   - 一句话推荐：雪景与回忆交织，适合安静夜晚。
   - 匹配点标签：纯爱、怀旧、唯美

5. **《步履不停》** 评分 8.8/10
   - 一句话推荐：一次家庭聚会，细腻到让人落泪。
   - 匹配点标签：治愈、家庭、慢节奏

```json
{"summary": "偏好治愈系、慢节奏、雨天氛围电影", "liked_genres": ["剧情", "家庭"], "moods": ["治愈", "雨天适配"]}
```

> 以上为模拟推荐，仅供界面调试使用。"""
    yield from _stream_text(text)
    prompts.extract_profile_updates(text)


# ============================================================
# AI 简报
# ============================================================


def stream_briefing(prompt: str, provider: dict | None = None) -> Iterable[str]:
    """AI 影评简报 SSE 流（mock）。"""
    logger.debug("[mock] stream_briefing called")
    text = """## 豆瓣 Top250 数据简报（模拟）

### 总体评价
样本以 8.5 分以上影片为主，整体质量极高，经典与近期佳作并存。

### 国家/地区分析
中国大陆、美国、日本、中国香港占据主导，其中华语电影在剧情片领域表现突出。

### 类型分析
剧情、爱情、喜剧是最主要的三大类型，悬疑与犯罪片数量虽少但评分集中度高。

### 时间趋势
90 年代至 2010 年代是高质量影片的高发期，近年新片入榜速度放缓。

### 推荐策略建议
1. 优先推荐评分 8.8 以上的剧情片，用户接受度最高。
2. 家庭模式开启时自动过滤恐怖、惊悚类型。
3.  rainy day 场景多推日本家庭/治愈片。
4. 新用户无画像时按类型多样性Top10兜底。
5. 收藏夹为空时避免过度偏向单一国家。

### 精选片单
1. 《肖申克的救赎》 2. 《霸王别姬》 3. 《阿甘正传》 4. 《千与千寻》 5. 《泰坦尼克号》 6. 《美丽人生》 7. 《星际穿越》 8. 《盗梦空间》 9. 《辛德勒的名单》 10. 《楚门的世界》

> 以上为模拟简报，仅供界面调试使用。"""
    yield from _stream_text(text)


# ============================================================
# 单部影片深度洞察
# ============================================================


def stream_movie_insight(prompt: str, provider: dict | None = None) -> Iterable[str]:
    """AI 单部影片深度洞察 SSE 流（mock）。"""
    logger.debug("[mock] stream_movie_insight called")
    text = """## 《肖申克的救赎》深度观影洞察

### 一句话总结
一个关于希望、自由与救赎的监狱寓言，被誉为影史最佳之一。

### 适合谁看
- 人群：成年观众、电影入门者、喜欢长线叙事的人
- 场景标签：周末大片、独自品味、经典重看

### 看点/亮点
1. **叙事结构**：双线并进，结局反转震撼。
2. **表演**：蒂姆·罗宾斯与摩根·弗里曼的对手戏克制而有力量。
3. **主题**：希望作为人类最后的自由，贯穿全片。
4. **细节**：海报、锤子、圣经等道具前后呼应。

### 同类型片库推荐
- 《阿甘正传》：同样温暖励志，适合连着看。
- 《美丽人生》：以喜剧外壳包裹沉重历史，家庭共赏。

> 以上为模拟洞察，仅供界面调试使用。"""
    yield from _stream_text(text)
