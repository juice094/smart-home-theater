"""
LLM 查询扩展
============
把用户的模糊电影查询扩展成多个检索关键词，提升 RAG 召回率。
不维护硬编码同义词表，扩展工作完全交给 LLM。
扩展结果缓存 1 小时，避免重复调用。
"""

import json
import logging

from web.services import cache as cache_service
from web.services.ai.core import _client

try:
    from core import config as app_config
except ImportError:
    import config as app_config

logger = logging.getLogger(__name__)

EXPANSION_PROMPT = """把用户的电影查询扩展成 3-6 个检索关键词。
关键词应覆盖：片名、演员、导演、系列、别名、英文原名。
只输出 JSON 数组，不要任何解释。

用户查询：{query}

输出格式：["关键词1", "关键词2", ...]"""


def expand_query(query: str, provider: dict | None = None) -> list[str]:
    """把单个查询扩展成多个检索词，结果去重并保留原查询。"""
    if not query or not query.strip():
        return []

    query = query.strip()

    # mock 模式避免调用真实 LLM，直接返回原查询
    if app_config.AI_MODE == "mock":
        return [query]

    cache_key = f"query_expansion:{query}"
    cached = cache_service.cache_get(cache_key, ttl=3600)
    if cached is not None:
        return cached

    messages = [
        {
            "role": "system",
            "content": "你是一位电影知识助手，擅长把模糊查询扩展成精确的检索关键词。",
        },
        {"role": "user", "content": EXPANSION_PROMPT.format(query=query)},
    ]

    try:
        client = _client(provider)
        model = provider.get("model") if provider else None
        response = client.chat.completions.create(
            model=model or "",
            messages=messages,
            temperature=0.1,
            max_tokens=120,
            stream=False,
        )
        content = response.choices[0].message.content or ""
        expanded = _parse_expansion(content)
        # 去重，原查询放在第一位
        seen = set()
        result = []
        for item in [query] + expanded:
            item = item.strip()
            if item and item.lower() not in seen:
                seen.add(item.lower())
                result.append(item)
        cache_service.cache_set(cache_key, result)
        return result
    except Exception as e:
        logger.warning("query expansion failed for '%s': %s", query, e)
        return [query]


def _parse_expansion(text: str) -> list[str]:
    """从 LLM 输出中解析 JSON 数组。"""
    text = text.strip()
    # 尝试直接解析
    try:
        data = json.loads(text)
        if isinstance(data, list):
            return [str(x).strip() for x in data if str(x).strip()]
    except json.JSONDecodeError:
        pass

    # 尝试从 markdown code block 中提取
    if "```" in text:
        parts = text.split("```")
        for part in parts:
            part = part.strip().lstrip("json").strip()
            try:
                data = json.loads(part)
                if isinstance(data, list):
                    return [str(x).strip() for x in data if str(x).strip()]
            except json.JSONDecodeError:
                continue

    # 尝试从方括号中提取
    start = text.find("[")
    end = text.rfind("]")
    if start != -1 and end != -1 and end > start:
        try:
            data = json.loads(text[start : end + 1])
            if isinstance(data, list):
                return [str(x).strip() for x in data if str(x).strip()]
        except json.JSONDecodeError:
            pass

    return []
