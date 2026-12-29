"""
web/routes/images.py 集成测试
"""

import sys
from pathlib import Path
from unittest.mock import MagicMock

ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT))


def test_proxy_image_invalid_url(client):
    r = client.get("/api/proxy-image?url=ftp://example.com")
    assert r.status_code == 400


def test_proxy_image_forbidden_domain(client, monkeypatch):
    r = client.get("/api/proxy-image?url=http://192.168.1.1/image.jpg")
    assert r.status_code == 403


def test_proxy_image_cache_hit(client, tmp_path, monkeypatch):
    # 构造一个假缓存文件（JPEG 文件头）
    fake_path = tmp_path / "poster.jpg"
    fake_path.write_bytes(b"\xff\xd8\xff" + b"fake_image_data")

    def fake_poster_cache_path(url):
        return fake_path

    monkeypatch.setattr("web.routes.images.poster_cache_path", fake_poster_cache_path)

    r = client.get("/api/proxy-image?url=https://img9.doubanio.com/pic.jpg")
    assert r.status_code == 200
    assert r.data == fake_path.read_bytes()
    assert "max-age=" in r.headers.get("Cache-Control", "")


def test_proxy_image_fetch_success(client, tmp_path, monkeypatch):
    fake_path = tmp_path / "poster_fetched.jpg"

    def fake_poster_cache_path(url):
        return fake_path

    monkeypatch.setattr("web.routes.images.poster_cache_path", fake_poster_cache_path)

    fake_resp = MagicMock()
    fake_resp.content = b"\xff\xd8\xff" + b"real_image_data"
    fake_resp.headers = {"Content-Type": "image/jpeg"}
    fake_resp.raise_for_status = MagicMock()

    def fake_requests_get(*args, **kwargs):
        return fake_resp

    monkeypatch.setattr("web.routes.images.requests.get", fake_requests_get)

    r = client.get("/api/proxy-image?url=https://img9.doubanio.com/pic.jpg")
    assert r.status_code == 200
    assert fake_path.exists()
