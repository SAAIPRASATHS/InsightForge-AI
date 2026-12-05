"""Project CRUD tests (ownership-scoped, authenticated)."""

PROJECTS_URL = "/api/v1/projects/"


async def test_create_project(client, auth_headers):
    resp = await client.post(
        PROJECTS_URL,
        json={"name": "Sales Analysis", "description": "Q4 pipeline", "tags": ["sales"]},
        headers=auth_headers,
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["name"] == "Sales Analysis"
    assert body["tags"] == ["sales"]
    assert body["dataset_count"] == 0
    assert body["insight_count"] == 0


async def test_create_project_requires_auth(client):
    resp = await client.post(PROJECTS_URL, json={"name": "Nope"})
    assert resp.status_code == 401


async def test_list_projects_is_scoped_to_owner(client, auth_headers):
    await client.post(PROJECTS_URL, json={"name": "Alpha"}, headers=auth_headers)
    await client.post(PROJECTS_URL, json={"name": "Beta"}, headers=auth_headers)

    resp = await client.get(PROJECTS_URL, headers=auth_headers)
    assert resp.status_code == 200
    names = {p["name"] for p in resp.json()}
    assert {"Alpha", "Beta"}.issubset(names)


async def test_get_project_by_id(client, auth_headers):
    created = await client.post(PROJECTS_URL, json={"name": "Gamma"}, headers=auth_headers)
    project_id = created.json()["id"]

    resp = await client.get(f"/api/v1/projects/{project_id}", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["id"] == project_id


async def test_get_missing_project_returns_404(client, auth_headers):
    resp = await client.get("/api/v1/projects/999999", headers=auth_headers)
    assert resp.status_code == 404


async def test_update_project(client, auth_headers):
    created = await client.post(PROJECTS_URL, json={"name": "Delta"}, headers=auth_headers)
    project_id = created.json()["id"]

    resp = await client.put(
        f"/api/v1/projects/{project_id}",
        json={"name": "Delta Renamed", "description": "updated"},
        headers=auth_headers,
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["name"] == "Delta Renamed"
    assert body["description"] == "updated"


async def test_delete_project_then_gone(client, auth_headers):
    created = await client.post(PROJECTS_URL, json={"name": "Ephemeral"}, headers=auth_headers)
    project_id = created.json()["id"]

    delete = await client.delete(f"/api/v1/projects/{project_id}", headers=auth_headers)
    assert delete.status_code == 204

    get = await client.get(f"/api/v1/projects/{project_id}", headers=auth_headers)
    assert get.status_code == 404


async def test_projects_are_isolated_between_users(client, auth_headers):
    await client.post(PROJECTS_URL, json={"name": "Private"}, headers=auth_headers)

    other = await client.post(
        "/api/v1/auth/register",
        json={"email": "other@example.com", "full_name": "Other User", "password": "Password123"},
    )
    assert other.status_code == 201
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": "other@example.com", "password": "Password123"},
    )
    other_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    resp = await client.get(PROJECTS_URL, headers=other_headers)
    assert resp.status_code == 200
    assert resp.json() == []
