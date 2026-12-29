"""
web/routes/users.py 集成测试
"""


def test_api_watchlist_crud(client):
    # 初始为空
    r = client.get("/api/watchlist")
    assert r.status_code == 200
    assert r.get_json() == []

    # 添加收藏
    r = client.post("/api/watchlist", json={"movie_title": "测试电影", "movie_url": "http://example.com"})
    assert r.status_code == 201
    data = r.get_json()
    assert data["movie_title"] == "测试电影"
    item_id = data["id"]

    # 查询
    r = client.get("/api/watchlist")
    assert r.status_code == 200
    assert len(r.get_json()) == 1

    # 删除
    r = client.delete(f"/api/watchlist/{item_id}")
    assert r.status_code == 200
    assert r.get_json()["deleted"] == 1

    r = client.get("/api/watchlist")
    assert r.get_json() == []


def test_api_preferences(client):
    r = client.put("/api/preferences", json={"family_mode": True})
    assert r.status_code == 200
    assert r.get_json()["updated"] is True

    r = client.get("/api/preferences")
    assert r.status_code == 200
    assert r.get_json()["family_mode"] == "true"


def test_api_user_profile(client):
    r = client.put("/api/user-profile", json={"favorite_genres": ["剧情"]})
    assert r.status_code == 200
    assert r.get_json()["updated"] is True
    assert "剧情" in r.get_json()["profile"]["favorite_genres"]

    r = client.get("/api/user-profile")
    assert r.status_code == 200
    assert "剧情" in r.get_json()["favorite_genres"]


def test_api_ai_chat_history(client):
    r = client.get("/api/ai/chat-history")
    assert r.status_code == 200
    assert r.get_json() == {"messages": []}

    r = client.post("/api/ai/chat-history", json={"messages": [{"role": "user", "content": "hi"}]})
    assert r.status_code == 200

    r = client.get("/api/ai/chat-history")
    assert len(r.get_json()["messages"]) == 1


def test_api_ai_chat_history_invalid_messages(client):
    r = client.post("/api/ai/chat-history", json={"messages": "not_a_list"})
    assert r.status_code == 400
