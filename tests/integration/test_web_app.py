"""
Web 应用集成测试
覆盖主要页面、API、静态资源。
"""


def test_index_page(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "智能家庭影院" in r.get_data(as_text=True)


def test_browse_page(client):
    r = client.get("/browse")
    assert r.status_code == 200
    assert "movie-grid" in r.get_data(as_text=True)


def test_movie_page(client):
    r = client.get("/movie?id=0")
    assert r.status_code == 200
    text = r.get_data(as_text=True)
    assert "立即播放" in text
    assert "数据洞察" in text


def test_tv_page(client):
    r = client.get("/tv")
    assert r.status_code == 200
    assert "tv-source-bar" in r.get_data(as_text=True)


def test_play_page(client):
    r = client.get("/play")
    assert r.status_code == 200
    assert "player" in r.get_data(as_text=True)


def test_api_movies(client):
    r = client.get("/api/movies")
    assert r.status_code == 200
    data = r.get_json()
    assert "data" in data
    assert "total" in data


def test_api_movie_detail(client):
    r = client.get("/api/movies/0")
    assert r.status_code == 200
    data = r.get_json()
    assert "片名" in data


def test_api_movie_insights(client):
    r = client.get("/api/movies/0/insights")
    assert r.status_code == 200
    data = r.get_json()
    assert "percentile" in data
    assert "genre_rank" in data


def test_api_summary(client):
    r = client.get("/api/summary")
    assert r.status_code == 200
    assert "total_movies" in r.get_json()


def test_api_datasets(client):
    for ds in ["genre_distribution", "country_distribution", "year_trend"]:
        r = client.get(f"/api/{ds}")
        assert r.status_code == 200
        assert isinstance(r.get_json(), list)


def test_api_search(client):
    r = client.get("/api/search?q=泰坦")
    assert r.status_code == 200
    data = r.get_json()
    assert "results" in data


def test_api_tvbox_community_sources(client):
    r = client.get("/api/tvbox/community-sources")
    assert r.status_code == 200
    data = r.get_json()
    assert "sources" in data
    assert len(data["sources"]) > 0


def test_static_css(client):
    r = client.get("/static/css/style.css")
    assert r.status_code == 200
    assert "text/css" in r.content_type


def test_static_js(client):
    r = client.get("/static/js/app.js")
    assert r.status_code == 200
    assert "javascript" in r.content_type or "octet-stream" in r.content_type


def test_static_player_js(client):
    r = client.get("/static/js/player.js")
    assert r.status_code == 200


def test_static_cache_control(client):
    r = client.get("/static/js/app.js")
    assert "public" in r.headers.get("Cache-Control", "")
    assert "max-age=" in r.headers.get("Cache-Control", "")


def test_api_summary_cache_control(client):
    r = client.get("/api/summary")
    assert r.status_code == 200
    assert "max-age=" in r.headers.get("Cache-Control", "")


def test_api_cache_clear(client):
    r = client.post("/api/cache/clear", json={"scope": "all"})
    assert r.status_code == 200
    data = r.get_json()
    assert data["ok"] is True


def test_dashboard_page(client):
    r = client.get("/dashboard")
    assert r.status_code == 200
    text = r.get_data(as_text=True)
    assert "数据探索" in text
    assert "chart-ratings" in text
    assert "chart-years" in text


def test_api_dashboard_data(client):
    r = client.get("/api/dashboard-data")
    assert r.status_code == 200
    data = r.get_json()
    assert "total_movies" in data
    assert "avg_rating" in data
    assert "genre_counts" in data
    assert "top_rated" in data
    assert "top_rated_by_genre" in data
    assert isinstance(data["top_rated"], list)


def test_api_dashboard_data_with_filters(client):
    r = client.get("/api/dashboard-data?year_min=1994&year_max=2001&genre=剧情")
    assert r.status_code == 200
    data = r.get_json()
    assert "total_movies" in data
    assert "year_distribution" in data
    for y in data["year_distribution"]:
        assert 1994 <= int(y["name"]) <= 2001


def test_api_dashboard_insight_stream(client):
    r = client.post("/api/dashboard-insight", json={"year_min": 1994, "year_max": 2001, "genre": "剧情"})
    assert r.status_code == 200
    assert "text/event-stream" in r.content_type
    text = r.get_data(as_text=True)
    assert text.startswith("data:") or "data:" in text


def test_api_smart_recommend_stream(client):
    r = client.post("/api/smart-recommend", json={"query": "憨豆先生", "top_k": 3})
    assert r.status_code == 200
    assert "text/event-stream" in r.content_type
    text = r.get_data(as_text=True)
    assert text.startswith("data:") or "data:" in text
