"""
页面路由。
"""

from flask import Blueprint, redirect, render_template, request

bp = Blueprint("pages", __name__)


@bp.route("/")
def index():
    return render_template("index.html")


@bp.route("/browse")
def browse():
    return render_template("browse.html")


@bp.route("/watchlist")
def watchlist_page():
    return render_template("watchlist.html")


@bp.route("/ai-briefing")
def ai_briefing_page():
    return render_template("ai_briefing.html")


@bp.route("/tv")
def tv_page():
    return render_template("tv.html")


@bp.route("/compare")
def compare_page():
    ids = request.args.get("ids", "")
    return render_template("compare.html", movie_ids=ids)


@bp.route("/play")
def play_page():
    return render_template("play.html")


@bp.route("/movie")
def movie_page():
    """影片详情页，支持 id 或 title 定位。"""
    movie_id = request.args.get("id", "")
    title = request.args.get("title", "")

    if not movie_id and title:
        # 通过片名查找对应 id，重定向到标准 id 链接
        from web.services.movies import load_movies

        movies = load_movies()
        title_lower = title.strip().lower()
        for m in movies:
            if str(m.get("片名", "")).strip().lower() == title_lower:
                return redirect(f"/movie?id={m.get('_id')}")
        return render_template("movie.html", movie_id="")

    return render_template("movie.html", movie_id=movie_id)


@bp.route("/dashboard")
def dashboard():
    """数据探索大屏页面。"""
    return render_template("dashboard.html")
