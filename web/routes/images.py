"""
图片代理路由。
"""

import os

import requests
from flask import Blueprint, Response, jsonify, make_response, request

from core import config as app_config
from web.utils import is_safe_image_url, is_valid_image, poster_cache_path

bp = Blueprint("api_images", __name__)


@bp.route("/api/proxy-image")
def proxy_image():
    """代理豆瓣等外部海报图片，带本地文件缓存。"""
    url = request.args.get("url", "").strip()
    if not url or not url.startswith(("http://", "https://")):
        return jsonify({"error": "无效 URL"}), 400
    if not is_safe_image_url(url):
        return jsonify({"error": "禁止访问内网或保留地址"}), 403

    cache_path = poster_cache_path(url)
    if cache_path.exists():
        content = cache_path.read_bytes()
        if is_valid_image(content):
            resp = make_response(
                Response(
                    content,
                    content_type=f"image/{cache_path.suffix.lstrip('.').replace('jpg', 'jpeg')}"
                    or "image/jpeg",
                )
            )
            resp.headers["Cache-Control"] = f"public, max-age={app_config.POSTER_CACHE_MAX_AGE}"
            return resp
        cache_path.unlink()

    try:
        # ponytail: 仅在配置了 HTTP_PROXY 时才使用代理并跳过 SSL 验证，
        # 避免无代理环境下因 verify=False 带来的中间人风险。
        proxies = None
        verify = True
        if os.environ.get("HTTP_PROXY"):
            proxy_url = os.environ.get("HTTP_PROXY")
            proxies = {"http": proxy_url, "https": proxy_url}
            verify = False

        resp = requests.get(
            url,
            headers={
                "Referer": app_config.IMAGE_REFERER,
                "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8",
                "User-Agent": app_config.IMAGE_USER_AGENT,
            },
            timeout=app_config.IMAGE_TIMEOUT,
            proxies=proxies,
            verify=verify,
        )
        resp.raise_for_status()
        content = resp.content

        if not is_valid_image(content):
            return jsonify({"error": "上游返回非图片内容，可能触发反爬"}), 502

        os.makedirs(cache_path.parent, exist_ok=True)
        cache_path.write_bytes(content)
        resp = make_response(
            Response(
                content,
                content_type=resp.headers.get("Content-Type", "image/jpeg"),
            )
        )
        resp.headers["Cache-Control"] = f"public, max-age={app_config.POSTER_CACHE_MAX_AGE}"
        return resp
    except Exception as e:
        return jsonify({"error": f"图片代理失败: {e}"}), 502
