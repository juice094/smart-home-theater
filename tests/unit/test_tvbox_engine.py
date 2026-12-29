"""
sources/tvbox/engine.py 单元测试
"""

import json

from sources.tvbox.engine import TVBoxConfig


def test_strip_comments():
    raw = """// header comment
{
    /* block
       comment */
    "sites": [{"key": "a", "name": "A"}]
}"""
    cleaned = TVBoxConfig._strip_comments(raw)
    assert "//" not in cleaned
    assert "/*" not in cleaned
    data = json.loads(cleaned)
    assert data["sites"][0]["key"] == "a"


def test_load_from_text(temp_tvbox_config):
    cfg = TVBoxConfig(path=temp_tvbox_config)
    assert cfg.loaded is True
    assert len(cfg.sources) == 1
    assert cfg.sources[0].key == "demo"


def test_list_sources(temp_tvbox_config):
    cfg = TVBoxConfig(path=temp_tvbox_config)
    sources = cfg.list_sources(only_cms=True, only_searchable=True)
    assert len(sources) == 1
    assert sources[0]["key"] == "demo"


def test_get_source(temp_tvbox_config):
    cfg = TVBoxConfig(path=temp_tvbox_config)
    s = cfg.get_source("demo")
    assert s is not None
    assert s.name == "演示源"
    assert cfg.get_source("not_exist") is None


def test_parse_episodes():
    item = {
        "vod_play_url": "第1集$http://a.com/1.m3u8#第2集$http://a.com/2.m3u8",
        "vod_play_from": "蓝光",
    }
    eps = TVBoxConfig._parse_episodes(item)
    assert len(eps) == 1
    assert eps[0]["flag"] == "蓝光"
    assert len(eps[0]["list"]) == 2
    assert eps[0]["list"][0]["name"] == "第1集"


def test_parse_episodes_multi_source():
    item = {
        "vod_play_url": "第1集$http://a.com/1.m3u8#第2集$http://a.com/2.m3u8$$$第1集$http://b.com/1.mp4",
        "vod_play_from": "蓝光$$$普清",
    }
    eps = TVBoxConfig._parse_episodes(item)
    assert len(eps) == 2
    assert eps[0]["flag"] == "蓝光"
    assert eps[1]["flag"] == "普清"
