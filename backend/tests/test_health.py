"""Health / root endpoint tests."""


async def test_root_returns_operational(client):
    resp = await client.get("/")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "operational"
    assert body["name"]


async def test_ping(client):
    resp = await client.get("/api/ping")
    assert resp.status_code == 200
    assert resp.json()["ping"] == "pong"
