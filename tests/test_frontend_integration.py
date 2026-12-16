"""Student 4: HTTP contract between vanilla JS and FastAPI."""

from test_api import auth, client, create_opportunity, register, token_for


def test_frontend_files_and_api_coexist(client):
    page = client.get("/")
    assert page.status_code == 200
    assert "/static/api.js" in page.text
    assert "/static/app.js" in page.text
    for filename in ("styles.css", "api.js", "app.js"):
        asset = client.get("/static/" + filename)
        assert asset.status_code == 200
        assert len(asset.content) > 100
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/opportunities").status_code == 200


def test_session_restoration_requires_valid_token(client):
    user = register(client, "browser@example.com", "student")
    token = token_for(client, user["email"])
    assert client.get("/auth/me").status_code == 401
    assert client.get("/auth/me", headers=auth("invalid")).status_code == 401
    restored = client.get("/auth/me", headers=auth(token))
    assert restored.status_code == 200
    assert restored.json() == user
    assert "password_hash" not in restored.json()


def test_server_search_and_organizer_filter(client):
    owner = register(client, "owner@example.com", "organizer")
    other = register(client, "other@example.com", "organizer")
    cleanup = create_opportunity(client, token_for(client, owner["email"]), "Cleanup")
    create_opportunity(client, token_for(client, other["email"]), "Tutoring")
    response = client.get("/opportunities", params={"keyword": "cleanup", "organizer_id": owner["id"]})
    assert [o["id"] for o in response.json()] == [cleanup["id"]]
    assert client.get("/opportunities", params={"keyword": "Tutoring", "organizer_id": owner["id"]}).json() == []


def test_duplicate_application_returns_conflict(client):
    owner = register(client, "owner@example.com", "organizer")
    student = register(client, "student@example.com", "student")
    opportunity = create_opportunity(client, token_for(client, owner["email"]))
    token = token_for(client, student["email"])
    url = f"/opportunities/{opportunity['id']}/applications"
    assert client.post(url, headers=auth(token)).status_code == 201
    duplicate = client.post(url, headers=auth(token))
    assert duplicate.status_code == 409
    assert len(client.get("/applications/me", headers=auth(token)).json()) == 1


def test_new_accounts_use_argon2(client, db):
    from sqlalchemy import select
    from app.models import User
    user = register(client, "argon@example.com", "student")
    stored = db.scalar(select(User).where(User.id == user["id"]))
    assert stored.password_hash.startswith("$argon2id$")
    assert token_for(client, user["email"])
