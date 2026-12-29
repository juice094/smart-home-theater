"""
web/services/user.py 单元测试
"""

import pytest

from web.services import user as user_service


@pytest.fixture
def client_context(client):
    """在测试应用上下文中运行，数据库已初始化。"""
    with client.application.app_context():
        yield


def test_watchlist_crud(client_context):
    # 添加
    result, status = user_service.add_watchlist("测试电影", "http://example.com/1")
    assert status == 201
    assert result["movie_title"] == "测试电影"

    # 重复添加返回已存在
    result2, status2 = user_service.add_watchlist("测试电影", "http://example.com/1")
    assert status2 == 200

    # 查询
    items = user_service.get_watchlist()
    assert len(items) == 1

    # 删除
    deleted = user_service.delete_watchlist(result["id"])
    assert deleted["deleted"] == result["id"]
    assert len(user_service.get_watchlist()) == 0


def test_add_watchlist_requires_title(client_context):
    result, status = user_service.add_watchlist("", "http://example.com/1")
    assert status == 400
    assert "error" in result


def test_preferences(client_context):
    user_service.update_preferences({"family_mode": True, "excluded_genres": "恐怖,惊悚"})
    prefs = user_service.get_preferences()
    assert prefs["family_mode"] == "true"
    assert prefs["excluded_genres"] == "恐怖,惊悚"


def test_user_profile(client_context):
    user_service.update_user_profile({"liked_genres": ["剧情"], "summary": "喜欢剧情片"})
    profile = user_service.get_user_profile()
    assert profile["liked_genres"] == ["剧情"]
    assert profile["summary"] == "喜欢剧情片"


def test_family_mode_filter(client_context, monkeypatch):
    monkeypatch.setattr(user_service, "is_family_mode", lambda: True)
    monkeypatch.setattr(user_service, "get_excluded_genres", lambda: {"恐怖"})

    assert user_service.movie_passes_family_mode({"类型": "剧情"}) is True
    assert user_service.movie_passes_family_mode({"类型": "剧情/恐怖"}) is False
