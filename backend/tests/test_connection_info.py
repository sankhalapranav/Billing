"""GET /api/settings/connection-info: the shop PC's own LAN address + port,
shown on the Settings page so the owner can type it into the Android app's
"Connect to your shop PC" screen (see frontend/src/pages/ConnectToServer.tsx)."""
import os


def test_connection_info_returns_ip_and_port(client):
    resp = client.get("/api/settings/connection-info")
    assert resp.status_code == 200
    body = resp.json()
    assert "ip" in body and isinstance(body["ip"], str) and body["ip"]
    assert "port" in body and isinstance(body["port"], int)


def test_connection_info_port_follows_the_active_port_env_var(client, monkeypatch):
    monkeypatch.setenv("PUSHKAR_ACTIVE_PORT", "9123")
    resp = client.get("/api/settings/connection-info")
    assert resp.json()["port"] == 9123


def test_connection_info_defaults_to_8000_without_the_env_var(client, monkeypatch):
    monkeypatch.delenv("PUSHKAR_ACTIVE_PORT", raising=False)
    resp = client.get("/api/settings/connection-info")
    assert resp.json()["port"] == 8000


def test_connection_info_requires_a_session(client):
    from fastapi.testclient import TestClient

    from app.main import app

    anon = TestClient(app)
    assert anon.get("/api/settings/connection-info").status_code == 401
