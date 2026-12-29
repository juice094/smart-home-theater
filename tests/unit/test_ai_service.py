"""
web/services/ai.py 单元测试
使用 mock 替代 OpenAI 客户端。
"""

from unittest.mock import MagicMock

from web.services import ai as ai_service
from web.services import user as user_service


def test_extract_profile_updates(client):
    """测试从 LLM 输出提取画像更新。"""
    text = '推荐几部剧情片。\n```json\n{"liked_genres": ["剧情"]}\n```'
    ai_service.extract_profile_updates(text)

    profile = user_service.get_user_profile()
    assert profile.get("liked_genres") == ["剧情"]


def test_find_movie_by_id_or_title():
    movies = [
        {"_id": 0, "片名": "A"},
        {"_id": 1, "片名": "B"},
    ]
    assert ai_service.find_movie_by_id_or_title(movies, movie_id=0)["片名"] == "A"
    assert ai_service.find_movie_by_id_or_title(movies, title="B")["片名"] == "B"
    assert ai_service.find_movie_by_id_or_title(movies, movie_id=100) is None


def test_build_recommend_prompt():
    movies = [
        {
            "片名": "A",
            "评分": "9.0",
            "类型": "剧情",
            "制片国家": "中国",
            "年份": "2000",
            "导演": "D",
            "片长": "100分钟",
            "简介": "简介A",
        },
    ]
    prompt = ai_service.build_recommend_prompt(movies, saved_titles=[], prefs={}, extra="")
    assert "A" in prompt
    assert "片库概况" in prompt


def test_build_movie_insight_prompt():
    movie = {
        "片名": "A",
        "评分": "9.0",
        "类型": "剧情",
        "年份": "2000",
        "导演": "D",
        "主演": "Actor",
        "片长": "100分钟",
        "制片国家": "中国",
        "简介": "简介",
        "_id": 0,
    }
    movies = [movie]
    prompt = ai_service.build_movie_insight_prompt(movie, movies)
    assert "A" in prompt
    assert "目标影片" in prompt


def test_build_briefing_prompt(tmp_path):
    csv_path = tmp_path / "movies_full.csv"
    csv_path.write_text(
        "片名,评分,类型,制片国家,年份\nA,9.0,剧情,中国,2000\n", encoding="utf-8-sig"
    )
    # monkeypatch WEB_DATA_DIR 指向临时目录
    import web.services.ai as ai_module

    original = ai_module.app_config.WEB_DATA_DIR
    ai_module.app_config.WEB_DATA_DIR = tmp_path
    try:
        prompt = ai_service.build_briefing_prompt(top_n=10)
        assert "数据统计摘要" in prompt
    finally:
        ai_module.app_config.WEB_DATA_DIR = original


def test_stream_sse():
    chunk1 = MagicMock()
    chunk1.choices[0].delta.content = "你好"
    chunk2 = MagicMock()
    chunk2.choices[0].delta.content = "世界"
    chunks = [chunk1, chunk2]

    events = list(ai_service._stream_sse(chunks))
    assert len(events) == 3  # 2 个内容事件 + 1 个 done 事件
    assert "你好世界" in events[-2]
    assert '"done": true' in events[-1]


def test_expand_query_mock_mode():
    """mock 模式下 expand_query 直接返回原查询，避免调用真实 LLM。"""
    result = ai_service.expand_query("憨豆先生")
    assert isinstance(result, list)
    assert result[0] == "憨豆先生"


def test_parse_expansion():
    """测试扩展结果解析函数对多种 LLM 输出格式的容错。"""
    from web.services.ai.query_expansion import _parse_expansion

    assert _parse_expansion('["憨豆", "Mr. Bean"]') == ["憨豆", "Mr. Bean"]
    assert _parse_expansion('```json\n["a", "b"]\n```') == ["a", "b"]
    assert _parse_expansion('some text ["x", "y"] trailing') == ["x", "y"]
    assert _parse_expansion('not json') == []


def test_build_smart_recommend_prompt_has_constraints():
    """smart-recommend prompt 应包含候选池约束。"""
    candidates = [
        {
            "片名": "A",
            "评分": "9.0",
            "类型": "剧情",
            "制片国家": "中国",
            "年份": "2000",
            "导演": "D",
            "主演": "Actor",
            "简介": "简介",
        }
    ]
    prompt = ai_service.build_smart_recommend_prompt("憨豆先生", candidates, top_k=1, profile={})
    assert "只能从上面的「候选电影」列表中挑选" in prompt
    assert "禁止编造" in prompt
    assert "片库中未找到直接匹配的电影" in prompt
