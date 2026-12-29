"""
AI 生产实现：LLM 客户端、SSE 流式输出与真实 provider 交互。

本模块包含核心调用逻辑（API key / gateway 配置、流式解析），
可根据需要选择是否随团队包分发；团队调试请使用 ai/mock.py。
"""

import contextlib
import json
import logging
from collections.abc import Iterable

from core import config as app_config
from web.services.ai import prompts

logger = logging.getLogger(__name__)


# ============================================================
# URL 规范化（借鉴 clarity-llm）
# ============================================================


def _normalize_base_url(url: str) -> str:
    """确保 base_url 以 /v1 结尾，同时避免重复 /v1/v1。"""
    base = (url or "").rstrip("/")
    if not base or base == "/v1":
        # ponytail: 空 base_url 时回退到 DeepSeek 官方地址，避免构造出非法 URL
        base = "https://api.deepseek.com"
    if base.endswith("/v1"):
        return base
    return f"{base}/v1"


def _chat_completions_url(base_url: str) -> str:
    """构建 /v1/chat/completions 完整 URL。"""
    return f"{_normalize_base_url(base_url)}/chat/completions"


def _models_url(base_url: str) -> str:
    """构建 /v1/models 完整 URL。"""
    return f"{_normalize_base_url(base_url)}/models"


# ============================================================
# 共享 HTTP client 与请求体 guard（借鉴 clarity-llm）
# ============================================================


_SHARED_HTTP_CLIENT = None


def _http_client():
    """返回共享的 requests Session，复用连接池。"""
    global _SHARED_HTTP_CLIENT
    if _SHARED_HTTP_CLIENT is None:
        import requests

        _SHARED_HTTP_CLIENT = requests.Session()
    return _SHARED_HTTP_CLIENT


MAX_MESSAGE_BODY_BYTES = 1_500_000


def _truncate_messages_by_bytes(messages: list[dict], max_bytes: int = MAX_MESSAGE_BODY_BYTES) -> list[dict]:
    """截断消息列表，保留 system 并优先保留最后一条 user 消息。"""
    total = sum(len(m.get("content", "").encode("utf-8")) for m in messages)
    if total <= max_bytes:
        return messages

    result = list(messages)
    # 找到最后一条 user 消息的索引；若无 user，则保留最后一条非 system 消息
    last_user = next(
        (i for i in range(len(result) - 1, -1, -1) if result[i].get("role") == "user"),
        None,
    )
    if last_user is None:
        last_user = next(
            (i for i in range(len(result) - 1, -1, -1) if result[i].get("role") != "system"),
            len(result) - 1,
        )

    # 先删除最旧非 system 消息，直到满足预算或只剩 system + last user
    while len(result) > 1:
        current = sum(len(m.get("content", "").encode("utf-8")) for m in result)
        if current <= max_bytes:
            break
        remove_idx = next(
            (i for i, m in enumerate(result) if m.get("role") != "system" and i != last_user),
            None,
        )
        if remove_idx is None:
            break
        result.pop(remove_idx)
        if remove_idx < last_user:
            last_user -= 1

    # 如果仍超预算，截断 system 消息
    current = sum(len(m.get("content", "").encode("utf-8")) for m in result)
    if current > max_bytes:
        for m in result:
            if m.get("role") == "system":
                content = m.get("content", "")
                budget = max_bytes - (current - len(content.encode("utf-8")))
                m["content"] = _truncate_text_to_bytes(content, budget)
                break
    return result


def _truncate_text_to_bytes(text: str, max_bytes: int) -> str:
    """按 UTF-8 字节截断文本，保留合法字符边界。"""
    encoded = text.encode("utf-8")
    if len(encoded) <= max_bytes:
        return text
    marker = "\n\n...[truncated]"
    budget = max(0, max_bytes - len(marker.encode("utf-8")))
    truncated = encoded[:budget]
    # 回退到合法字符边界
    while truncated and (truncated[-1] & 0xC0) == 0x80:
        truncated = truncated[:-1]
    return truncated.decode("utf-8", errors="ignore") + marker


# ============================================================
# 客户端与 SSE 工具
# ============================================================


def _client(provider: dict | None = None):
    """创建 OpenAI 兼容客户端。"""
    from openai import OpenAI

    if provider:
        api_key = provider.get("api_key") or "no-key"
        base_url = _normalize_base_url(provider.get("base_url", ""))
        return OpenAI(api_key=api_key, base_url=base_url)

    if app_config.USE_CLARITY_GATEWAY:
        # clarity-gateway 等本地 LLM 网关，api_key 仅作占位，由网关管理真实凭据
        return OpenAI(api_key="clarity-gateway", base_url=_normalize_base_url(app_config.CLARITY_GATEWAY_URL))

    return OpenAI(api_key=app_config.DEEPSEEK_API_KEY, base_url=_normalize_base_url(app_config.DEEPSEEK_BASE_URL))


def _base_payload(messages: list[dict], temperature: float, max_tokens: int, model: str | None = None) -> dict:
    # ponytail: 防止 model 为空字符串导致 LLM 接口报错
    effective_model = model or app_config.DEEPSEEK_MODEL or "deepseek-chat"
    return {
        "model": effective_model,
        "messages": _truncate_messages_by_bytes(messages),
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": True,
    }


def _stream_sse(chunks) -> Iterable[str]:
    """把 OpenAI 流式响应转换为 SSE 格式。"""
    full = ""
    for chunk in chunks:
        if chunk.choices[0].delta.content:
            text = chunk.choices[0].delta.content
            full += text
            yield f"data: {json.dumps({'content': text, 'full': full}, ensure_ascii=False)}\n\n"
    yield f"data: {json.dumps({'done': True, 'full': full}, ensure_ascii=False)}\n\n"


def _sse_error(e: Exception) -> str:
    """把异常封装为 SSE 错误事件。"""
    cls_name = type(e).__name__
    if cls_name == "BadRequestError":
        msg = f"请求参数错误：{e}"
    elif cls_name == "AuthenticationError":
        msg = "API Key 无效或已过期，请检查 AI 设置"
    elif cls_name == "RateLimitError":
        msg = "AI 接口限流，请稍后再试"
    else:
        msg = f"AI 调用失败：{e}"
    return f"data: {json.dumps({'error': msg}, ensure_ascii=False)}\n\n"


def _stream_via_requests(payload: dict, provider: dict | None = None) -> Iterable[str]:
    """当 openai 包不可用时，使用 requests 手写 SSE。"""
    if provider:
        base_url = provider.get("base_url", "")
        api_key = provider.get("api_key") or "no-key"
    elif app_config.USE_CLARITY_GATEWAY:
        base_url = app_config.CLARITY_GATEWAY_URL
        api_key = "clarity-gateway"
    else:
        base_url = app_config.DEEPSEEK_BASE_URL
        api_key = app_config.DEEPSEEK_API_KEY

    # 对 fallback 路径同样做消息截断（OpenAI 客户端路径由 _base_payload 处理）
    if "messages" in payload:
        payload["messages"] = _truncate_messages_by_bytes(payload["messages"])

    resp = _http_client().post(
        _chat_completions_url(base_url),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json=payload,
        stream=True,
        timeout=120,
    )
    if not resp.ok:
        msg = f"AI 接口请求失败 ({resp.status_code})"
        with contextlib.suppress(Exception):
            msg += f": {resp.text[:200]}"
        yield f"data: {json.dumps({'error': msg}, ensure_ascii=False)}\n\n"
        return
    full = ""
    for line in resp.iter_lines(decode_unicode=True):
        if line and line.startswith("data: "):
            ds = line[6:]
            if ds == "[DONE]":
                yield f"data: {json.dumps({'done': True, 'full': full}, ensure_ascii=False)}\n\n"
                break
            try:
                j = json.loads(ds)
                c = j["choices"][0]["delta"].get("content", "")
                if c:
                    full += c
                    yield f"data: {json.dumps({'content': c, 'full': full}, ensure_ascii=False)}\n\n"
            except (json.JSONDecodeError, KeyError):
                continue


# ============================================================
# 个性化推荐
# ============================================================


def stream_recommend(prompt: str, provider: dict | None = None) -> Iterable[str]:
    """AI 个性化推荐 SSE 流。"""
    model = provider.get("model") if provider else None
    messages = [
        {
            "role": "system",
            "content": "你是一位专业的智能家庭影院 AI 选片助手，善于根据家庭偏好推荐电影。",
        },
        {"role": "user", "content": prompt},
    ]
    try:
        client = _client(provider)
        response = client.chat.completions.create(
            **_base_payload(messages, temperature=0.8, max_tokens=2048, model=model)
        )
        yield from _stream_sse(response)
    except ImportError:
        yield from _stream_via_requests(
            _base_payload(messages, temperature=0.8, max_tokens=2048, model=model),
            provider,
        )
    except Exception as e:
        logger.exception("stream_recommend 失败")
        yield _sse_error(e)


# ============================================================
# RAG 模糊找片
# ============================================================


def stream_smart_recommend(prompt: str, provider: dict | None = None) -> Iterable[str]:
    """RAG 模糊找片 SSE 流。"""
    model = provider.get("model") if provider else None
    try:
        client = _client(provider)
        response = client.chat.completions.create(
            **_base_payload(
                [
                    {
                        "role": "system",
                        "content": "你是一位专业的电影推荐助手，善于把模糊描述转化为精准推荐，并持续学习用户偏好。",
                    },
                    {"role": "user", "content": prompt},
                ],
                temperature=0.8,
                max_tokens=2048,
                model=model,
            )
        )
        full = ""
        for event in _stream_sse(response):
            yield event
            # 从最后一个 data 事件中解析 full 文本，用于提取画像更新
            if event.startswith("data: ") and '"full":' in event:
                try:
                    payload = json.loads(event[6:])
                    full = payload.get("full", full)
                except json.JSONDecodeError:
                    pass
        prompts.extract_profile_updates(full)
    except Exception as e:
        logger.exception("stream_smart_recommend 失败")
        yield _sse_error(e)


# ============================================================
# AI 简报
# ============================================================


def stream_briefing(prompt: str, provider: dict | None = None) -> Iterable[str]:
    """AI 影评简报 SSE 流。"""
    model = provider.get("model") if provider else None
    try:
        client = _client(provider)
        response = client.chat.completions.create(
            **_base_payload(
                [
                    {
                        "role": "system",
                        "content": "你是一位专业的电影数据分析师，擅长从数据中洞察趋势并提供决策建议。",
                    },
                    {"role": "user", "content": prompt},
                ],
                temperature=0.7,
                max_tokens=4096,
                model=model,
            )
        )
        yield from _stream_sse(response)
    except Exception as e:
        logger.exception("stream_briefing 失败")
        yield _sse_error(e)


# ============================================================
# 单部影片深度洞察
# ============================================================


def stream_movie_insight(prompt: str, provider: dict | None = None) -> Iterable[str]:
    """AI 单部影片深度洞察 SSE 流。"""
    model = provider.get("model") if provider else None
    try:
        client = _client(provider)
        response = client.chat.completions.create(
            **_base_payload(
                [
                    {
                        "role": "system",
                        "content": "你是一位专业的电影解读助手，善于提炼影片亮点并给出精准推荐。",
                    },
                    {"role": "user", "content": prompt},
                ],
                temperature=0.7,
                max_tokens=2048,
                model=model,
            )
        )
        yield from _stream_sse(response)
    except Exception as e:
        logger.exception("stream_movie_insight 失败")
        yield _sse_error(e)
