"""
web/services/cache.py 单元测试
"""

import time

import pytest

from web.services import cache as cache_service


@pytest.fixture
def client_context(client):
    """在测试应用上下文中运行。"""
    with client.application.app_context():
        yield


def test_cache_set_and_get(client_context):
    cache_service.cache_set("test:key", {"foo": "bar"})
    assert cache_service.cache_get("test:key", ttl=60) == {"foo": "bar"}


def test_cache_get_expired(client_context):
    cache_service.cache_set("test:expired", "value")
    assert cache_service.cache_get("test:expired", ttl=1) == "value"
    time.sleep(1.1)
    assert cache_service.cache_get("test:expired", ttl=1) is None


def test_cache_get_missing(client_context):
    assert cache_service.cache_get("test:missing", ttl=60) is None


def test_cache_delete(client_context):
    cache_service.cache_set("test:delete", "value")
    cache_service.cache_delete("test:delete")
    assert cache_service.cache_get("test:delete", ttl=60) is None


def test_cache_delete_prefix(client_context):
    cache_service.cache_set("test:a:1", "1")
    cache_service.cache_set("test:a:2", "2")
    cache_service.cache_set("test:b:1", "3")
    deleted = cache_service.cache_delete_prefix("test:a:")
    assert deleted == 2
    assert cache_service.cache_get("test:a:1", ttl=60) is None
    assert cache_service.cache_get("test:a:2", ttl=60) is None
    assert cache_service.cache_get("test:b:1", ttl=60) == "3"
