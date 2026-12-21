"""IP allowlist for the basic-auth web login (app/netacl.py)."""
import base64

import pytest

from app import main


def basic(user="admin", pw="pw"):
    return {"Authorization": "Basic " + base64.b64encode(f"{user}:{pw}".encode()).decode()}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(main, "WEB_USER", "admin")
    monkeypatch.setattr(main, "WEB_PASS", "pw")
    monkeypatch.delenv("EMBY_PRUNE_API_ALLOWED_IPS", raising=False)
    monkeypatch.delenv("EMBY_PRUNE_TRUST_PROXY", raising=False)
    return main.app.test_client()


def test_login_allowlist(client, monkeypatch):
    assert client.get("/api/settings", headers=basic()).status_code != 401  # off by default: the login works
    monkeypatch.setenv("EMBY_PRUNE_API_ALLOWED_IPS", "203.0.113.0/24")  # the test client is 127.0.0.1
    assert client.get("/api/settings", headers=basic()).status_code == 403
    monkeypatch.setenv("EMBY_PRUNE_API_ALLOWED_IPS", "10.0.0.0/8, 127.0.0.1")
    assert client.get("/api/settings", headers=basic()).status_code != 403
    monkeypatch.setenv("EMBY_PRUNE_API_ALLOWED_IPS", "not-an-ip")  # only bad entries: nobody
    assert client.get("/api/settings", headers=basic()).status_code == 403
    # a wrong password is still a plain 401, whatever the list says
    assert client.get("/api/settings", headers=basic(pw="nope")).status_code == 401


def test_allowlist_proxy_header(client, monkeypatch):
    monkeypatch.setenv("EMBY_PRUNE_API_ALLOWED_IPS", "198.51.100.7")
    monkeypatch.setenv("EMBY_PRUNE_TRUST_PROXY", "1")
    ok = {**basic(), "X-Forwarded-For": "1.2.3.4, 198.51.100.7"}  # last entry = added by the proxy
    assert client.get("/api/settings", headers=ok).status_code != 403
    forged = {**basic(), "X-Forwarded-For": "198.51.100.7, 1.2.3.4"}
    assert client.get("/api/settings", headers=forged).status_code == 403
    monkeypatch.delenv("EMBY_PRUNE_TRUST_PROXY")
    assert client.get("/api/settings", headers=ok).status_code == 403  # header ignored without the option
