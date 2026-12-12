from fastapi.routing import APIRoute

from main import app

KEY = {"X-API-Key": "test-key"}


def test_root(client):
    assert client.get("/").json()["status"] == "ok"


def test_health(client):
    assert client.get("/health").json() == {"status": "healthy"}


def test_api_key_check(client):
    assert client.get("/api/ping").status_code == 401
    assert client.get("/api/ping", headers={"X-API-Key": "wrong"}).status_code == 401
    assert client.get("/api/ping", headers={"X-API-Key": "\xe9".encode("latin-1")}).status_code == 401
    assert client.get("/api/ping", headers=KEY).json()["status"] == "authenticated"


def test_every_api_route_requires_key(client):
    # Guards future phases: a router added outside the protected /api router fails here.
    api_routes = [r for r in app.routes if isinstance(r, APIRoute) and r.path.startswith("/api")]
    assert api_routes
    for route in api_routes:
        for method in route.methods:
            assert client.request(method, route.path).status_code == 401, route.path

