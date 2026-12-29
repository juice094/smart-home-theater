"""
web/services/tvbox.py 单元测试
使用 mock 替代外部 TVBox 引擎。
"""

from unittest.mock import MagicMock

import pytest

from web.services import tvbox as tvbox_service


@pytest.fixture
def mock_engine(client, tmp_path, monkeypatch):
    """返回一个 mock 引擎，并 monkeypatch 到 tvbox_service._engine。"""
    engine = MagicMock()
    cfg = MagicMock()
    cfg.loaded = True
    cfg.raw = {"sites": [{"key": "test", "name": "测试源"}]}
    cfg.list_sources.return_value = [{"key": "test", "name": "测试源"}]
    cfg.search.return_value = [{"vod_id": "1", "vod_name": "测试影片"}]
    cfg.detail.return_value = {"vod_id": "1", "vod_name": "测试影片", "episodes": []}
    cfg.resolve_play_url.return_value = "http://example.com/play.m3u8"
    cfg.load_from_url.return_value = True
    cfg.load_from_text.return_value = True
    engine.get_config.return_value = cfg
    monkeypatch.setattr(tvbox_service, "_tvbox_engine", engine)
    return engine, cfg


def test_get_config_status(mock_engine):
    status = tvbox_service.get_config_status()
    assert status["loaded"] is True
    assert status["source_count"] == 1


def test_load_config_from_url(mock_engine):
    ok, error = tvbox_service.load_config(url="http://example.com/config.json")
    assert ok is True
    assert error is None


def test_load_config_from_raw(mock_engine):
    ok, error = tvbox_service.load_config(raw='{"sites":[]}')
    assert ok is True
    assert error is None


def test_load_config_missing_params(mock_engine):
    ok, error = tvbox_service.load_config()
    assert ok is False
    assert "缺少" in error


def test_list_sources(mock_engine):
    loaded, sources = tvbox_service.list_sources()
    assert loaded is True
    assert len(sources) == 1


def test_search_vod(mock_engine):
    results, error = tvbox_service.search_vod("测试")
    assert error is None
    assert len(results) == 1


def test_search_vod_cache_hit(mock_engine):
    _, cfg = mock_engine
    tvbox_service.search_vod("缓存测试")
    cfg.search.return_value = [{"vod_id": "2", "vod_name": "不应返回"}]
    results, error = tvbox_service.search_vod("缓存测试")
    assert error is None
    assert len(results) == 1
    assert results[0]["vod_name"] == "测试影片"


def test_get_vod_detail(mock_engine):
    data, error = tvbox_service.get_vod_detail("test", "1")
    assert error is None
    assert data["vod_id"] == "1"


def test_get_vod_detail_cached(mock_engine):
    tvbox_service.cache_detail("test", "1", {"cached": True})
    data, error = tvbox_service.get_vod_detail("test", "1")
    assert error is None
    assert data == {"cached": True}


def test_resolve_play_url(mock_engine):
    resolved, error = tvbox_service.resolve_play_url("http://input.com/1")
    assert error is None
    assert resolved == "http://example.com/play.m3u8"


def test_resolve_play_url_cache_hit(mock_engine):
    _, cfg = mock_engine
    tvbox_service.resolve_play_url("http://cache-test.com/1")
    cfg.resolve_play_url.return_value = "http://example.com/other.m3u8"
    resolved, error = tvbox_service.resolve_play_url("http://cache-test.com/1")
    assert error is None
    assert resolved == "http://example.com/play.m3u8"


def test_get_community_sources():
    sources = tvbox_service.get_community_sources()
    assert "sources" in sources
    assert len(sources["sources"]) > 0
