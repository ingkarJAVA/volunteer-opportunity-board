import pytest
from fastapi.testclient import TestClient

from app.database import get_db
from app.main import app


@pytest.fixture
def client(db, monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "test-only-secret-key-that-is-long-enough")

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def register(client, email, role, password="password-123"):
    response = client.post("/auth/register", json={
        "username": email.split("@")[0], "email": email, "password": password, "role": role,
    })
    assert response.status_code == 201, response.text
    return response.json()


def token_for(client, email, password="password-123"):
    response = client.post("/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def create_opportunity(client, organizer_token, title="Campus cleanup"):
    response = client.post("/opportunities", headers=auth(organizer_token), json={
        "title": title,
        "description": "Help clean the campus park.",
        "category": "Environment",
        "location": "Almaty",
    })
    assert response.status_code == 201, response.text
    return response.json()


def test_registration_login_and_password_hash_is_private(client):
    user = register(client, "STUDENT@example.com", "student")
    assert user["email"] == "student@example.com"
    assert "password_hash" not in user
    assert "password" not in user
    assert token_for(client, "student@example.com")


def test_duplicate_email_is_case_insensitive(client):
    register(client, "person@example.com", "student")
    response = client.post("/auth/register", json={
        "username": "second", "email": "PERSON@example.com",
        "password": "password-123", "role": "student",
    })
    assert response.status_code == 409


def test_bad_credentials_and_missing_auth_are_rejected(client):
    register(client, "student@example.com", "student")
    bad_login = client.post("/auth/login", json={
        "email": "student@example.com", "password": "wrong-password",
    })
    assert bad_login.status_code == 401
    assert client.post("/opportunities", json={}).status_code == 401


def test_only_organizers_create_and_only_owner_edits_or_deletes(client):
    register(client, "org1@example.com", "organizer")
    register(client, "org2@example.com", "organizer")
    register(client, "student@example.com", "student")
    org1 = token_for(client, "org1@example.com")
    org2 = token_for(client, "org2@example.com")
    student = token_for(client, "student@example.com")
    opportunity = create_opportunity(client, org1)
    body = {"title": "Changed title"}

    assert client.post("/opportunities", headers=auth(student), json={}).status_code == 403
    assert client.put(f"/opportunities/{opportunity['id']}", headers=auth(org2), json=body).status_code == 403
    assert client.delete(f"/opportunities/{opportunity['id']}", headers=auth(org2)).status_code == 403
    updated = client.put(f"/opportunities/{opportunity['id']}", headers=auth(org1), json=body)
    assert updated.status_code == 200
    assert updated.json()["title"] == "Changed title"


def test_student_application_and_organizer_ownership_and_status_workflow(client):
    register(client, "owner@example.com", "organizer")
    register(client, "other@example.com", "organizer")
    register(client, "volunteer@example.com", "student")
    owner = token_for(client, "owner@example.com")
    other = token_for(client, "other@example.com")
    student = token_for(client, "volunteer@example.com")
    opportunity = create_opportunity(client, owner)
    opportunity_id = opportunity["id"]

    application = client.post(f"/opportunities/{opportunity_id}/applications", headers=auth(student))
    assert application.status_code == 201
    application_id = application.json()["id"]
    assert application.json()["status"] == "pending"
    assert client.get(f"/opportunities/{opportunity_id}/applications", headers=auth(other)).status_code == 403
    assert client.get("/applications/me", headers=auth(student)).json()[0]["id"] == application_id

    decision_url = f"/applications/{application_id}/decision"
    completed_early = client.patch(decision_url, headers=auth(owner), json={"status": "completed"})
    assert completed_early.status_code == 409
    approve = client.patch(decision_url, headers=auth(owner), json={"status": "approved"})
    assert approve.status_code == 200
    assert approve.json()["completed_at"] is None
    complete = client.patch(decision_url, headers=auth(owner), json={"status": "completed"})
    assert complete.status_code == 200
    assert complete.json()["completed_at"] is not None
    assert client.patch(decision_url, headers=auth(student), json={"status": "rejected"}).status_code == 403


def test_opportunity_with_applications_cannot_be_deleted(client):
    register(client, "organizer@example.com", "organizer")
    register(client, "student@example.com", "student")
    organizer = token_for(client, "organizer@example.com")
    student = token_for(client, "student@example.com")
    opportunity = create_opportunity(client, organizer)
    client.post(f"/opportunities/{opportunity['id']}/applications", headers=auth(student))
    response = client.delete(f"/opportunities/{opportunity['id']}", headers=auth(organizer))
    assert response.status_code == 409


def test_public_filters_and_invalid_fields(client):
    register(client, "org@example.com", "organizer")
    organizer = token_for(client, "org@example.com")
    create_opportunity(client, organizer)
    assert len(client.get("/opportunities?category=enviro&location=almaty").json()) == 1
    assert client.get("/opportunities?category=healthcare").json() == []
    invalid = client.post("/opportunities", headers=auth(organizer), json={
        "title": "", "description": "x", "category": "x", "location": "x",
    })
    assert invalid.status_code == 422
