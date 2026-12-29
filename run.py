#!/usr/bin/env python3
"""
项目根目录启动入口。
用法:
    python run.py
环境变量见 .env.example。
"""

import os
import socket
import sys
from pathlib import Path

# 自动加载 .env 文件（如果存在）
try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).parent / ".env")
except ImportError:
    pass

# 让 web / sources / core 包内的绝对导入生效
ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

from core import config as app_config
from web import app


def _port_in_use(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


if __name__ == "__main__":
    port = app_config.FLASK_PORT
    # Debug 模式下 Flask reloader 会启动子进程，子进程不应重复检查端口占用。
    if os.environ.get("WERKZEUG_RUN_MAIN") != "true" and _port_in_use(port):
        print(f"⚠️ 端口 {port} 已被占用，请检查是否有旧进程未退出，或设置 FLASK_PORT 环境变量更换端口。")
        sys.exit(1)

    print(f"🚀 启动服务: http://127.0.0.1:{port}")
    app.app.run(
        debug=app.app.debug,
        host="0.0.0.0",
        port=port,
        threaded=True,
    )
