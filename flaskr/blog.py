from datetime import datetime
from datetime import timezone

from flask import Blueprint
from flask import flash
from flask import g
from flask import redirect
from flask import render_template
from flask import request
from flask import url_for
from werkzeug.exceptions import abort

from .auth import login_required
from .db import get_db

bp = Blueprint("blog", __name__)

STATUS_DRAFT = "draft"
STATUS_PUBLISHED = "published"
STATUSES = (STATUS_DRAFT, STATUS_PUBLISHED)

# Поля записи, общие для всех запросов (пользовательских данных в них нет).
_POST_COLUMNS = (
    "p.id, title, body, created, published_at, status, author_id, username"
)


def _now():
    """Текущее время UTC в том же формате, что и CURRENT_TIMESTAMP в SQLite."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def _read_status(form, default):
    """Прочитать состояние из формы.

    Если поле отсутствует или содержит неизвестное значение, вернуть
    ``default``. Для новой записи это черновик, для существующей текущее
    состояние записи, поэтому неполный запрос не меняет состояние.
    """
    status = form.get("status")
    return status if status in STATUSES else default


@bp.route("/")
def index():
    """Show all published posts, most recently published first."""
    db = get_db()
    posts = db.execute(
        f"SELECT {_POST_COLUMNS}"
        " FROM post p JOIN user u ON p.author_id = u.id"
        " WHERE p.status = ?"
        " ORDER BY COALESCE(p.published_at, p.created) DESC, p.id DESC",
        (STATUS_PUBLISHED,),
    ).fetchall()
    return render_template("blog/index.html", posts=posts)


@bp.route("/drafts")
@login_required
def drafts():
    """Show the drafts of the current user, newest first."""
    db = get_db()
    posts = db.execute(
        f"SELECT {_POST_COLUMNS}"
        " FROM post p JOIN user u ON p.author_id = u.id"
        " WHERE p.author_id = ? AND p.status = ?"
        " ORDER BY p.created DESC, p.id DESC",
        (g.user["id"], STATUS_DRAFT),
    ).fetchall()
    return render_template("blog/drafts.html", posts=posts)


def get_post(id, check_author=True):
    """Get a post and its author by id.

    Checks that the id exists and optionally that the current user is
    the author.

    Чужой черновик неотличим от несуществующей записи: в обоих случаях
    возвращается одинаковый ответ 404, поэтому перебором id нельзя узнать,
    есть ли у кого-то черновик.

    :param id: id of post to get
    :param check_author: require the current user to be the author
    :return: the post with author information
    :raise 404: if the post doesn't exist or is a draft of another user
    :raise 403: if the current user isn't the author of a published post
    """
    post = (
        get_db()
        .execute(
            f"SELECT {_POST_COLUMNS}"
            " FROM post p JOIN user u ON p.author_id = u.id"
            " WHERE p.id = ?",
            (id,),
        )
        .fetchone()
    )

    if post is None:
        abort(404)

    if check_author and post["author_id"] != g.user["id"]:
        abort(404 if post["status"] == STATUS_DRAFT else 403)

    return post


def get_visible_post(id):
    """Get a post for viewing: published for everyone, draft for its author."""
    post = get_post(id, check_author=False)

    if post["status"] == STATUS_DRAFT and (
        g.user is None or g.user["id"] != post["author_id"]
    ):
        abort(404)

    return post


@bp.route("/<int:id>/")
def detail(id):
    """Show one post. A draft is shown only to its author."""
    return render_template("blog/detail.html", post=get_visible_post(id))


@bp.route("/create", methods=("GET", "POST"))
@login_required
def create():
    """Create a new post (draft or published) for the current user."""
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
            published_at = _now() if status == STATUS_PUBLISHED else None
            db = get_db()
            db.execute(
                "INSERT INTO post (title, body, author_id, status, published_at)"
                " VALUES (?, ?, ?, ?, ?)",
                (title, body, g.user["id"], status, published_at),
            )
            db.commit()

            if status == STATUS_DRAFT:
                flash("Черновик сохранён.")
                return redirect(url_for("blog.drafts"))
            return redirect(url_for("blog.index"))

    return render_template("blog/create.html")


@bp.route("/<int:id>/update", methods=("GET", "POST"))
@login_required
def update(id):
    """Update a post, including its state, if the current user is the author."""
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
            db.execute(
                "UPDATE post SET title = ?, body = ?, status = ? WHERE id = ?",
                (title, body, status, id),
            )
            if status != post["status"]:
                # дата публикации меняется только при смене состояния
                published_at = _now() if status == STATUS_PUBLISHED else None
                db.execute(
                    "UPDATE post SET published_at = ? WHERE id = ?",
                    (published_at, id),
                )
            db.commit()

            if status == STATUS_DRAFT:
                return redirect(url_for("blog.drafts"))
            return redirect(url_for("blog.index"))

    return render_template("blog/update.html", post=post)


@bp.route("/<int:id>/publish", methods=("POST",))
@login_required
def publish(id):
    """Publish a draft of the current user."""
    post = get_post(id)

    if post["status"] == STATUS_DRAFT:
        db = get_db()
        db.execute(
            "UPDATE post SET status = ?, published_at = ? WHERE id = ?",
            (STATUS_PUBLISHED, _now(), id),
        )
        db.commit()
        flash("Запись опубликована.")

    return redirect(url_for("blog.index"))


@bp.route("/<int:id>/delete", methods=("POST",))
@login_required
def delete(id):
    """Delete a post.

    Ensures that the post exists and that the logged in user is the
    author of the post.
    """
    post = get_post(id)
    db = get_db()
    db.execute("DELETE FROM post WHERE id = ?", (id,))
    db.commit()

    if post["status"] == STATUS_DRAFT:
        return redirect(url_for("blog.drafts"))
    return redirect(url_for("blog.index"))
