"""
web/routes/admin.py 集成测试
"""

def test_admin_without_token_allows_when_unset(client, monkeypatch):
    monkeypatch.delenv("ADMIN_TOKEN", raising=False)
    r = client.get("/api/admin/refresh/status")
    assert r.status_code == 200


def test_admin_with_token_rejects_invalid(client, monkeypatch):
    monkeypatch.setenv("ADMIN_TOKEN", "secret")
    r = client.get("/api/admin/refresh/status")
    assert r.status_code == 401
    assert "未授权" in r.get_json()["error"]


def test_admin_with_token_accepts_valid(client, monkeypatch):
    monkeypatch.setenv("ADMIN_TOKEN", "secret")
    r = client.get(
        "/api/admin/refresh/status",
        headers={"X-Admin-Token": "secret"},
    )
    assert r.status_code == 200
    assert "running" in r.get_json()


def test_cache_clear_movies(client, monkeypatch):
    monkeypatch.delenv("ADMIN_TOKEN", raising=False)
    r = client.post("/api/cache/clear", json={"scope": "movies"})
    assert r.status_code == 200
    data = r.get_json()
    assert data["ok"] is True
    assert data["scope"] == "movies"


def test_admin_analyze_requires_valid_token(client, monkeypatch):
    monkeypatch.setenv("ADMIN_TOKEN", "secret")
    r = client.post("/api/admin/analyze")
    assert r.status_code == 401


def test_admin_analyze_success_with_token(client, monkeypatch):
    monkeypatch.setenv("ADMIN_TOKEN", "secret")

    called = []

    def fake_trigger_analyze():
        called.append(1)
        return {"ok": True}

    import web.routes.admin as admin_module

    monkeypatch.setattr(admin_module.enrichment_service, "trigger_analyze", fake_trigger_analyze)

    r = client.post(
        "/api/admin/analyze",
        headers={"X-Admin-Token": "secret"},
    )
    assert r.status_code == 200
    assert r.get_json() == {"ok": True}
    assert called


def test_admin_refresh_invalid_mode(client, monkeypatch):
    monkeypatch.delenv("ADMIN_TOKEN", raising=False)
    r = client.post("/api/admin/refresh", json={"mode": "invalid"})
    assert r.status_code == 400
