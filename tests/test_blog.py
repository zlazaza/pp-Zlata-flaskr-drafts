import pytest

from flaskr.db import get_db


def test_index(client, auth):
    response = client.get("/")
    assert b"Log In" in response.data
    assert b"Register" in response.data

    auth.login()
    response = client.get("/")
    assert b"test title" in response.data
    assert b"by test on 2018-01-01" in response.data
    assert b"test\nbody" in response.data
    assert b'href="/1/update"' in response.data


@pytest.mark.parametrize("path", ("/create", "/1/update", "/1/delete"))
def test_login_required(client, path):
    response = client.post(path)
    assert response.headers["Location"] == "/auth/login"


def test_author_required(app, client, auth):
    # change the post author to another user
    with app.app_context():
        db = get_db()
        db.execute("UPDATE post SET author_id = 2 WHERE id = 1")
        db.commit()

    auth.login()
    # current user can't modify other user's post
    assert client.post("/1/update").status_code == 403
    assert client.post("/1/delete").status_code == 403
    # current user doesn't see edit link
    assert b'href="/1/update"' not in client.get("/").data


@pytest.mark.parametrize("path", ("/2/update", "/2/delete"))
def test_exists_required(client, auth, path):
    auth.login()
    assert client.post(path).status_code == 404


def test_create(client, auth, app):
    auth.login()
    assert client.get("/create").status_code == 200
    client.post("/create", data={"title": "created", "body": ""})

    with app.app_context():
        db = get_db()
        count = db.execute("SELECT COUNT(id) FROM post").fetchone()[0]
        assert count == 2


def test_update(client, auth, app):
    auth.login()
    assert client.get("/1/update").status_code == 200
    client.post("/1/update", data={"title": "updated", "body": ""})

    with app.app_context():
        db = get_db()
        post = db.execute("SELECT * FROM post WHERE id = 1").fetchone()
        assert post["title"] == "updated"


@pytest.mark.parametrize("path", ("/create", "/1/update"))
def test_create_update_validate(client, auth, path):
    auth.login()
    response = client.post(path, data={"title": "", "body": ""})
    assert b"Title is required." in response.data


def test_delete(client, auth, app):
    auth.login()
    response = client.post("/1/delete")
    assert response.headers["Location"] == "/"

    with app.app_context():
        db = get_db()
        post = db.execute("SELECT * FROM post WHERE id = 1").fetchone()
        assert post is None


def test_feed_hides_drafts(client):
    html = client.get("/").data
    assert b"test title" in html
    assert b"draft title" not in html


def test_author_sees_own_drafts(auth, client):
    auth.login()
    assert b"draft title" in client.get("/drafts").data


def test_drafts_requires_login(client):
    assert client.get("/drafts").headers["Location"] == "/auth/login"


def test_other_user_drafts_list_is_empty(auth, client):
    auth.login("other", "test")
    assert b"draft title" not in client.get("/drafts").data


def test_guest_cannot_open_draft_by_link(client):
    assert client.get("/2/").status_code == 404


def test_other_user_cannot_open_or_edit_draft(auth, client):
    auth.login("other", "test")
    assert client.get("/2/").status_code == 404
    assert client.get("/2/update").status_code == 404
    assert client.post("/2/publish").status_code == 404
    assert client.post("/2/delete").status_code == 404


def test_author_opens_own_draft(auth, client):
    auth.login()
    assert client.get("/2/").status_code == 200


def test_publish_moves_to_feed(auth, client, app):
    auth.login()
    client.post("/2/publish")
    assert b"draft title" in client.get("/").data
    assert b"draft title" not in client.get("/drafts").data


def test_create_draft_not_in_feed(auth, client):
    auth.login()
    client.post("/create", data={"title": "d1", "body": "x", "status": "draft"})
    assert b"d1" not in client.get("/").data
    assert b"d1" in client.get("/drafts").data


def test_invalid_status_falls_back_to_draft(auth, client):
    auth.login()
    client.post("/create", data={"title": "bad", "body": "x", "status": "hack"})
    assert b"bad" not in client.get("/").data
