"""
Web 层通用工具函数
不包含 Flask 请求上下文依赖，可被 services/routes 共享。
"""

import hashlib
import ipaddress
import socket
from pathlib import Path
from urllib.parse import urlparse

from core import config as app_config


def poster_cache_path(url: str) -> Path:
    """根据图片 URL 生成本地缓存路径。"""
    ext = ".jpg"
    if "." in url.rsplit("/", 1)[-1]:
        ext = "." + url.rsplit("/", 1)[-1].rsplit(".", 1)[-1].split("?")[0]
        if ext.lower() not in {".jpg", ".jpeg", ".png", ".webp", ".gif"}:
            ext = ".jpg"
    name = hashlib.md5(url.encode("utf-8")).hexdigest() + ext
    return app_config.POSTER_CACHE_DIR / name


def is_valid_image(content: bytes) -> bool:
    """校验响应内容是否为真实图片（而非反爬脚本/HTML）。"""
    if len(content) < 8:
        return False
    magic = content[:8]
    # JPEG: FF D8 FF; PNG: 89 50 47 0D 0A 1A 0A; GIF: GIF87a / GIF89a; WebP: RIFF....WEBP
    return (
        magic.startswith(b"\xff\xd8\xff")
        or magic.startswith(b"\x89PNG\r\n\x1a\n")
        or magic.startswith(b"GIF87a")
        or magic.startswith(b"GIF89a")
        or (magic.startswith(b"RIFF") and content[8:12] == b"WEBP")
    )


def is_safe_image_url(url: str) -> bool:
    """检查 URL 目标是否为安全的公网地址（防止 SSRF 攻击）。"""
    hostname = urlparse(url).hostname
    if not hostname:
        return False
    # 信任的豆瓣图片域名白名单（不需要 DNS 解析，最快路径）
    if hostname.endswith(".doubanio.com") or hostname in app_config.IMAGE_DOMAIN_WHITELIST:
        return True
    try:
        ip = ipaddress.ip_address(socket.getaddrinfo(hostname, None)[0][4][0])
    except (OSError, ValueError, IndexError):
        return False
    return not (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )
