"""
智能家庭影院 — Flask 后端
===========================
应用入口与 Blueprint 注册中心。

业务逻辑已拆分到：
- web/routes/   页面与 API 路由
- web/services/ 数据/AI/TVBox/用户状态服务
- web/utils.py  通用工具函数
- core/config.py 全局配置
"""

from pathlib import Path

# 自动加载 .env 文件
try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).parent.parent / ".env")
except ImportError:
    pass

from flask import Flask, make_response, send_file

from core import config as app_config
from web.routes import admin, datasets, images, movies, pages, sse, tvbox, users
from web.services import db as db_service


def create_app() -> Flask:
    """应用工厂：创建 Flask app 并注册所有 Blueprint。"""
    app = Flask(
        __name__,
        template_folder=str(app_config.WEB_TEMPLATES_DIR),
        static_folder=None,
    )

    # 请求结束时关闭数据库连接
    app.teardown_appcontext(db_service.close_db)

    # 显式静态文件路由（避免某些导入方式下默认 static 路由失效）
    @app.route("/static/<path:filename>")
    def static_files(filename):
        resp = make_response(send_file(app_config.WEB_STATIC_DIR / filename))
        resp.headers["Cache-Control"] = (
            f"public, max-age={app_config.STATIC_CACHE_MAX_AGE}, immutable"
        )
        return resp

    # 注册 Blueprint
    app.register_blueprint(pages.bp)
    app.register_blueprint(datasets.bp)
    app.register_blueprint(movies.bp)
    app.register_blueprint(users.bp)
    app.register_blueprint(images.bp)
    app.register_blueprint(admin.bp)
    app.register_blueprint(sse.bp)
    app.register_blueprint(tvbox.bp)

    return app


app = create_app()

# 启动时初始化数据库
with app.app_context():
    db_service.init_db()


if __name__ == "__main__":
    print("=" * 60)
    print("  🎬 智能家庭影院 · Smart Home Theater")
    print("=" * 60)
    print(f"  访问地址: http://127.0.0.1:{app_config.FLASK_PORT}")
    app.run(host="0.0.0.0", port=app_config.FLASK_PORT, debug=app_config.FLASK_DEBUG)
