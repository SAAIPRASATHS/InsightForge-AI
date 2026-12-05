"""Authentication flow tests: register, login, refresh, profile."""

from tests.conftest import TEST_EMAIL, TEST_FULL_NAME, TEST_PASSWORD

REGISTER_URL = "/api/v1/auth/register"
LOGIN_URL = "/api/v1/auth/login"


async def test_register_creates_user(client):
    resp = await client.post(
        REGISTER_URL,
        json={"email": TEST_EMAIL, "full_name": TEST_FULL_NAME, "password": TEST_PASSWORD},
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["email"] == TEST_EMAIL
    assert body["full_name"] == TEST_FULL_NAME
    assert "id" in body


async def test_register_rejects_duplicate_email(client, registered_user):
    resp = await client.post(REGISTER_URL, json=registered_user)
    assert resp.status_code == 400
    assert "already registered" in resp.json()["detail"].lower()


async def test_register_rejects_weak_password(client):
    resp = await client.post(
        REGISTER_URL,
        json={"email": "weak@example.com", "full_name": "Weak Pass", "password": "alllowercase"},
    )
    assert resp.status_code == 422


async def test_login_returns_tokens(client, registered_user):
    resp = await client.post(
        LOGIN_URL,
        json={"email": registered_user["email"], "password": registered_user["password"]},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["access_token"]
    assert body["refresh_token"]
    assert body["token_type"] == "bearer"


async def test_login_wrong_password_is_unauthorized(client, registered_user):
    resp = await client.post(
        LOGIN_URL,
        json={"email": registered_user["email"], "password": "WrongPassword1"},
    )
    assert resp.status_code == 401


async def test_me_requires_authentication(client):
    resp = await client.get("/api/v1/auth/me")
    assert resp.status_code == 401


async def test_me_returns_current_user(client, auth_headers):
    resp = await client.get("/api/v1/auth/me", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["email"] == TEST_EMAIL


async def test_update_me_changes_full_name(client, auth_headers):
    resp = await client.put(
        "/api/v1/auth/me", params={"full_name": "Renamed User"}, headers=auth_headers
    )
    assert resp.status_code == 200
    assert resp.json()["full_name"] == "Renamed User"


async def test_refresh_token_issues_new_tokens(client, registered_user):
    login = await client.post(
        LOGIN_URL,
        json={"email": registered_user["email"], "password": registered_user["password"]},
    )
    refresh_token = login.json()["refresh_token"]

    resp = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
    assert resp.status_code == 200
    body = resp.json()
    assert body["access_token"]
    assert body["refresh_token"]
