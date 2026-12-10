import json
from pathlib import Path

import pytest

from flaskr.db import get_db

CASES_FILE = Path(__file__).parent.parent / "test-data" / "form_cases.json"
CASES = json.loads(CASES_FILE.read_text(encoding="utf8"))

DRAFT_TITLE = "Draft-only-title"
OTHER_USER = ("other", "other")


@pytest.fixture
def draft_id(app):
    """Черновик пользователя test (id=1). Общие данные data.sql не меняем."""
    with app.app_context():
        db = get_db()
        cur = db.execute(
            "INSERT INTO post (title, body, author_id, status)"
            " VALUES (?, 'secret-body', 1, 'draft')",
            (DRAFT_TITLE,),
        )
        db.commit()
        return cur.lastrowid


def get_row(app, id):
    with app.app_context():
        return get_db().execute("SELECT * FROM post WHERE id = ?", (id,)).fetchone()


# --- FR-1, FR-3: состояние и общая лента -------------------------------------


def test_existing_posts_are_published(client):
    """FR-8: запись из исходных данных (без статуса) попадает в ленту."""
    assert b"test title" in client.get("/").data


def test_feed_hides_drafts_from_everyone(client, auth, draft_id):
    assert DRAFT_TITLE.encode() not in client.get("/").data  # гость
    auth.login()
    assert DRAFT_TITLE.encode() not in client.get("/").data  # автор
    auth.logout()
    auth.login(*OTHER_USER)
    assert DRAFT_TITLE.encode() not in client.get("/").data  # другой пользователь


def test_both_kinds_are_stored(app, client, auth):
    auth.login()
    client.post("/create", data={"title": "d", "body": "", "status": "draft"})
    client.post("/create", data={"title": "p", "body": "", "status": "published"})
    with app.app_context():
        rows = get_db().execute(
            "SELECT status FROM post WHERE id > 1 ORDER BY id"
        ).fetchall()
    assert [r["status"] for r in rows] == ["draft", "published"]


def test_feed_sorted_by_publication_date(app, client):
    with app.app_context():
        db = get_db()
        db.execute(
            "INSERT INTO post (title, body, author_id, created, status, published_at)"
            " VALUES ('Published-late', 'b', 1, '2017-01-01 00:00:00',"
            " 'published', '2026-12-01 10:00:00')"
        )
        db.execute(
            "INSERT INTO post (title, body, author_id, created, status)"
            " VALUES ('No-published-at', 'b', 1, '2026-12-05 00:00:00', 'published')"
        )
        db.commit()
    html = client.get("/").data.decode()
    # сначала запись с датой 2026-12-05, затем 2026-12-01, затем 2018-01-01
    assert (
        html.index("No-published-at")
        < html.index("Published-late")
        < html.index("test title")
    )
    assert "on 2026-12-01" in html  # показывается дата публикации, а не создания


# --- FR-2: выбор состояния в редакторе ---------------------------------------


def test_editor_has_status_select(client, auth):
    auth.login()
    for path in ("/create", "/1/update"):
        html = client.get(path).data
        assert b'name="status"' in html
        assert "Черновик".encode() in html
        assert "Опубликовано".encode() in html


def test_update_selects_current_status(client, auth, draft_id):
    auth.login()
    html = client.get(f"/{draft_id}/update").data.decode()
    assert '<option value="draft" selected>' in html
    html = client.get("/1/update").data.decode()
    assert '<option value="published" selected>' in html


@pytest.mark.parametrize("path", ("/create", "/1/update"))
def test_validation_error_keeps_selected_status(client, auth, path):
    auth.login()
    response = client.post(
        path, data={"title": "", "body": "x", "status": "draft"}
    )
    assert b"Title is required." in response.data
    assert b'<option value="draft" selected>' in response.data


def test_update_changes_state_both_ways(app, client, auth):
    auth.login()
    client.post("/1/update", data={"title": "test title", "body": "", "status": "draft"})
    assert get_row(app, 1)["status"] == "draft"
    assert get_row(app, 1)["published_at"] is None
    assert b"test title" not in client.get("/").data

    client.post(
        "/1/update", data={"title": "test title", "body": "", "status": "published"}
    )
    assert get_row(app, 1)["status"] == "published"
    assert get_row(app, 1)["published_at"] is not None
    assert b"test title" in client.get("/").data


def test_update_without_status_keeps_state(app, client, auth):
    """Неполный запрос не должен снимать запись с публикации."""
    auth.login()
    client.post("/1/update", data={"title": "renamed", "body": ""})
    assert get_row(app, 1)["status"] == "published"


def test_update_with_unknown_status_keeps_state(app, client, auth):
    auth.login()
    client.post("/1/update", data={"title": "renamed", "body": "", "status": "hack"})
    assert get_row(app, 1)["status"] == "published"


# --- Данные: корректные, граничные, ошибочные (test-data/form_cases.json) -----


@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_create_form_cases(app, client, auth, case):
    form = dict(case["form"])
    expect = case["expect"]
    if "repeat_title" in case:
        form["title"] = form["title"] * case["repeat_title"]
        expect = {**expect, "title": expect["title"] * case["repeat_title"]}

    auth.login()
    response = client.post("/create", data=form)

    with app.app_context():
        rows = get_db().execute("SELECT title, status FROM post WHERE id > 1").fetchall()

    if expect["saved"]:
        assert len(rows) == 1
        assert rows[0]["title"] == expect["title"]
        assert rows[0]["status"] == expect["status"]
    else:
        assert rows == []
        assert expect["error"].encode() in response.data


def test_html_in_title_is_escaped(client, auth):
    auth.login()
    client.post(
        "/create",
        data={"title": "<script>alert(1)</script>", "body": "x", "status": "published"},
    )
    html = client.get("/").data
    assert b"<script>alert(1)</script>" not in html
    assert b"&lt;script&gt;" in html


# --- FR-4, FR-5: список черновиков, редактирование, публикация -----------------


def test_drafts_requires_login(client):
    response = client.get("/drafts")
    assert response.headers["Location"] == "/auth/login"


def test_drafts_shows_only_own(client, auth, app, draft_id):
    with app.app_context():
        db = get_db()
        db.execute(
            "INSERT INTO post (title, body, author_id, status)"
            " VALUES ('Other-draft', 'b', 2, 'draft')"
        )
        db.commit()

    auth.login()
    html = client.get("/drafts").data
    assert DRAFT_TITLE.encode() in html
    assert b"Other-draft" not in html
    assert f'href="/{draft_id}/update"'.encode() in html
    assert f'action="/{draft_id}/publish"'.encode() in html
    assert b"test title" not in html  # опубликованные сюда не попадают


def test_publish_moves_draft_to_feed(app, client, auth, draft_id):
    auth.login()
    response = client.post(f"/{draft_id}/publish")
    assert response.headers["Location"] == "/"
    assert get_row(app, draft_id)["status"] == "published"
    assert get_row(app, draft_id)["published_at"] is not None
    assert DRAFT_TITLE.encode() in client.get("/").data
    assert DRAFT_TITLE.encode() not in client.get("/drafts").data


def test_publish_only_by_post(client, auth, draft_id):
    auth.login()
    assert client.get(f"/{draft_id}/publish").status_code == 405


def test_publish_already_published_does_not_change_date(app, client, auth):
    auth.login()
    before = get_row(app, 1)["published_at"]
    client.post("/1/publish")
    assert get_row(app, 1)["published_at"] == before


def test_delete_draft_returns_to_drafts(client, auth, draft_id):
    auth.login()
    response = client.post(f"/{draft_id}/delete")
    assert response.headers["Location"] == "/drafts"


# --- FR-6: доступ к чужому черновику по прямой ссылке --------------------------


def test_author_opens_own_draft(client, auth, draft_id):
    auth.login()
    response = client.get(f"/{draft_id}/")
    assert response.status_code == 200
    assert DRAFT_TITLE.encode() in response.data


def test_published_post_is_open_for_guest(client):
    assert client.get("/1/").status_code == 200


def test_guest_cannot_open_draft(client, draft_id):
    assert client.get(f"/{draft_id}/").status_code == 404


@pytest.mark.parametrize(
    "method, suffix",
    (("get", "/"), ("get", "/update"), ("post", "/update"),
     ("post", "/publish"), ("post", "/delete")),
)
def test_other_user_gets_404_on_foreign_draft(app, client, auth, draft_id, method, suffix):
    auth.login(*OTHER_USER)
    response = getattr(client, method)(f"/{draft_id}{suffix}")
    assert response.status_code == 404
    assert get_row(app, draft_id) is not None  # ничего не удалено и не изменено
    assert get_row(app, draft_id)["status"] == "draft"


@pytest.mark.parametrize("suffix", ("/update", "/publish", "/delete"))
def test_guest_is_redirected_from_draft_actions(client, draft_id, suffix):
    response = client.post(f"/{draft_id}{suffix}")
    assert response.headers["Location"] == "/auth/login"


def test_missing_post_and_foreign_draft_look_the_same(client, auth, draft_id):
    """Ответ не должен выдавать, что чужой черновик существует."""
    auth.login(*OTHER_USER)
    foreign = client.get(f"/{draft_id}/")
    missing = client.get("/9999/")
    assert foreign.status_code == missing.status_code == 404
    assert foreign.data == missing.data


def test_other_user_still_gets_403_on_published_post(client, auth):
    """Поведение исходного приложения сохранено."""
    auth.login(*OTHER_USER)
    assert client.post("/1/update").status_code == 403
    assert client.post("/1/delete").status_code == 403
