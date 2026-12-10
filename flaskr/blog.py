from flask import (
    Blueprint, flash, g, redirect, render_template, request, url_for
)
from werkzeug.exceptions import abort

from flaskr.auth import login_required
from flaskr.db import get_db

bp = Blueprint("blog", __name__)

STATUS_DRAFT = "draft"
STATUS_PUBLISHED = "published"
ALLOWED_STATUSES = (STATUS_DRAFT, STATUS_PUBLISHED)


def _read_status(form, default):
    """Берём состояние из формы.

    Если поля нет или значение неизвестно, возвращаем default:
    для новой записи это черновик, для существующей её текущее состояние.
    """
    status = form.get("status")
    return status if status in ALLOWED_STATUSES else default


def get_post(id, check_author=True):
    """Получить пост для изменения (update/delete/publish). Только автор."""
    post = (
        get_db()
        .execute(
            "SELECT p.id, title, body, created, published_at, status,"
            " author_id, username"
            " FROM post p JOIN user u ON p.author_id = u.id"
            " WHERE p.id = ?",
            (id,),
        )
        .fetchone()
    )

    if post is None:
        abort(404)

    if check_author and post["author_id"] != g.user["id"]:
        # Не раскрываем существование чужого черновика
        abort(404 if post["status"] == STATUS_DRAFT else 403)

    return post


def get_visible_post(id):
    """Получить пост для просмотра: опубликованный — всем, черновик — только автору."""
    post = get_post(id, check_author=False)

    if post["status"] == STATUS_DRAFT:
        if g.user is None or g.user["id"] != post["author_id"]:
            abort(404)

    return post


@bp.route("/")
def index():
    """Общая лента: только опубликованные записи."""
    db = get_db()
    posts = db.execute(
        "SELECT p.id, title, body, created, published_at, status,"
        " author_id, username"
        " FROM post p JOIN user u ON p.author_id = u.id"
        " WHERE p.status = 'published'"
        " ORDER BY COALESCE(p.published_at, p.created) DESC, p.id DESC"
    ).fetchall()
    return render_template("blog/index.html", posts=posts)


@bp.route("/drafts")
@login_required
def drafts():
    """Личный список черновиков текущего пользователя."""
    db = get_db()
    posts = db.execute(
        "SELECT p.id, title, body, created, status, author_id, username"
        " FROM post p JOIN user u ON p.author_id = u.id"
        " WHERE p.author_id = ? AND p.status = 'draft'"
        " ORDER BY p.created DESC, p.id DESC",
        (g.user["id"],),
    ).fetchall()
    return render_template("blog/drafts.html", posts=posts)


@bp.route("/<int:id>/")
def detail(id):
    """Просмотр записи по прямой ссылке (с проверкой доступа к черновикам)."""
    post = get_visible_post(id)
    return render_template("blog/detail.html", post=post)


@bp.route("/create", methods=("GET", "POST"))
@login_required
def create():
    if request.method == "POST":
        title = request.form["title"].strip()
        body = request.form["body"]
        status = _read_status(request.form, STATUS_DRAFT)
        error = None

        if not title:
            error = "Title is required."

        if error is not None:
            flash(error)
        else:
            db = get_db()
            db.execute(
                "INSERT INTO post (title, body, author_id, status, published_at)"
                " VALUES (?, ?, ?, ?,"
                "  CASE WHEN ? = 'published' THEN CURRENT_TIMESTAMP END)",
                (title, body, g.user["id"], status, status),
            )
            db.commit()
            if status == STATUS_DRAFT:
                flash("Черновик сохранён.")
                return redirect(url_for("blog.drafts"))
            return redirect(url_for("blog.index"))

    return render_template("blog/create.html", post=None)


@bp.route("/<int:id>/update", methods=("GET", "POST"))
@login_required
def update(id):
    post = get_post(id)

    if request.method == "POST":
        title = request.form["title"].strip()
        body = request.form["body"]
        status = _read_status(request.form, post["status"])
        error = None

        if not title:
            error = "Title is required."

        if error is not None:
            flash(error)
        else:
            db = get_db()
            # published_at ставим только при первой публикации;
            # при возврате в черновик — сбрасываем
            db.execute(
                "UPDATE post SET title = ?, body = ?, status = ?,"
                " published_at = CASE"
                "   WHEN ? = 'published' THEN COALESCE(published_at, CURRENT_TIMESTAMP)"
                "   ELSE NULL END"
                " WHERE id = ?",
                (title, body, status, status, id),
            )
            db.commit()
            if status == STATUS_DRAFT:
                return redirect(url_for("blog.drafts"))
            return redirect(url_for("blog.index"))

    return render_template("blog/update.html", post=post)


@bp.route("/<int:id>/publish", methods=("POST",))
@login_required
def publish(id):
    """Быстрая публикация черновика из списка."""
    post = get_post(id)  # проверка автора
    if post["status"] == STATUS_DRAFT:
        db = get_db()
        db.execute(
            "UPDATE post SET status = 'published',"
            " published_at = CURRENT_TIMESTAMP WHERE id = ?",
            (id,),
        )
        db.commit()
        flash("Запись опубликована.")
    return redirect(url_for("blog.index"))


@bp.route("/<int:id>/delete", methods=("POST",))
@login_required
def delete(id):
    post = get_post(id)
    db = get_db()
    db.execute("DELETE FROM post WHERE id = ?", (id,))
    db.commit()
    if post["status"] == STATUS_DRAFT:
        return redirect(url_for("blog.drafts"))
    return redirect(url_for("blog.index"))
