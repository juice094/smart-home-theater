"""
AI 服务公开接口

根据 core.config.AI_MODE 自动选择实现：
  - "mock":     web/services/ai/mock.py（团队调试，无真实 LLM 调用）
  - "production": web/services/ai/core.py（真实 LLM 调用）

本模块导出的函数签名保持稳定，业务层（routes/sse.py）无需关心底层实现。
"""

try:
    from core import config as app_config
except ImportError:
    import config as app_config

# prompt 构建与共享工具（mock / production 共用）
from web.services.ai.prompts import (
    build_briefing_prompt,
    build_dashboard_insight_prompt,
    build_movie_insight_prompt,
    build_recommend_prompt,
    build_smart_recommend_prompt,
    extract_profile_updates,
    find_movie_by_id_or_title,
)
from web.services.ai.query_expansion import expand_query

# 保持与旧 web.services.ai 相同的 rag_engine 访问路径
try:
    from web import rag_engine
except ImportError:
    import rag_engine


# 按 AI_MODE 选择流式实现
if app_config.AI_MODE == "mock":
    from web.services.ai.mock import (
        _stream_sse,
        stream_briefing,
        stream_movie_insight,
        stream_recommend,
        stream_smart_recommend,
    )
else:
    from web.services.ai.core import (
        _stream_sse,
        stream_briefing,
        stream_movie_insight,
        stream_recommend,
        stream_smart_recommend,
    )


__all__ = [
    "rag_engine",
    # prompt 与工具
    "build_recommend_prompt",
    "build_smart_recommend_prompt",
    "build_briefing_prompt",
    "build_dashboard_insight_prompt",
    "build_movie_insight_prompt",
    "expand_query",
    "extract_profile_updates",
    "find_movie_by_id_or_title",
    # 流式生成
    "stream_recommend",
    "stream_smart_recommend",
    "stream_briefing",
    "stream_movie_insight",
    "_stream_sse",
]
