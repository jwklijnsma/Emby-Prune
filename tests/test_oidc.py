"""Single sign-on (app/oidc.py + the /auth/* routes) against a fake OIDC provider."""
import base64
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlencode, urlparse

import pytest

from app import main
from app.oidc import OIDC, OIDCError


def _jwt(claims: dict) -> str:
    def enc(d):
        return base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b"=").decode()
    return f"{enc({'alg': 'RS256'})}.{enc(claims)}.sig"


class FakeIdP:
    """Discovery + token endpoint. The test sets the claims the next token carries."""

    def __init__(self):
        self.claims: dict = {}
        self.token_status = 200
        self.last: dict = {}
        idp = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _json(self, code, data):
                body = json.dumps(data).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                if self.path.endswith("/.well-known/openid-configuration"):
                    return self._json(200, {"issuer": idp.issuer,
                                            "authorization_endpoint": idp.base + "/authorize",
                                            "token_endpoint": idp.base + "/token",
                                            "end_session_endpoint": idp.base + "/end"})
                return self._json(404, {})

            def do_POST(self):
                n = int(self.headers.get("Content-Length", 0))
                idp.last = {k: v[0] for k, v in parse_qs(self.rfile.read(n).decode()).items()}
                if idp.token_status != 200:
                    return self._json(idp.token_status, {"error": "invalid_grant"})
                return self._json(200, {"access_token": "at", "id_token": _jwt(idp.claims)})

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.base = f"http://127.0.0.1:{self.srv.server_address[1]}"
        self.issuer = self.base + "/application/o/emby-prune/"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


@pytest.fixture
def idp():
    i = FakeIdP()
    yield i
    i.close()


@pytest.fixture
def client(idp, monkeypatch):
    oidc = OIDC(idp.issuer, "emby-prune", "s3cret", "http://emby-prune.test", ["homelab-admins"],
                cookie="emby_prune_session")
    monkeypatch.setattr(main, "OIDC_CLIENT", oidc)
    monkeypatch.setattr(main, "WEB_USER", "admin")
    monkeypatch.setattr(main, "WEB_PASS", "pw")
    return main.app.test_client()


def login(client, idp, groups=("homelab-admins",), nonce=None, iss=None, aud="emby-prune", exp=None):
    r = client.get("/auth/login")
    assert r.status_code == 302
    q = parse_qs(urlparse(r.headers["Location"]).query)
    assert q["code_challenge_method"] == ["S256"]
    assert q["redirect_uri"] == ["http://emby-prune.test/auth/callback"]
    idp.claims = {"iss": iss or idp.issuer, "aud": aud, "exp": exp or time.time() + 300,
                  "nonce": nonce or q["nonce"][0], "preferred_username": "akadmin",
                  "groups": list(groups)}
    return client.get("/auth/callback?" + urlencode({"code": "c0de", "state": q["state"][0]})), q


def test_page_sends_browser_to_login(client):
    r = client.get("/")
    assert r.status_code == 302 and r.headers["Location"].endswith("/auth/login")
    assert client.get("/?local=1").status_code == 401          # basic auth prompt instead


def test_full_login_and_logout(client, idp):
    r, _ = login(client, idp)
    assert r.status_code == 302 and "SameSite=Lax" in r.headers["Set-Cookie"]
    assert idp.last["code_verifier"] and idp.last["code"] == "c0de"
    assert client.get("/api/settings").status_code == 200       # test client keeps the cookie
    r = client.get("/auth/logout")
    assert r.status_code == 302 and r.headers["Location"] == idp.base + "/end"
    assert client.get("/api/settings").status_code == 401


def test_basic_auth_still_works(client):
    import base64 as b64
    cred = b64.b64encode(b"admin:pw").decode()
    assert client.get("/api/settings", headers={"Authorization": f"Basic {cred}"}).status_code == 200
    assert client.get("/api/settings").status_code == 401


def test_sso_only_denies_without_session(client, monkeypatch):
    monkeypatch.setattr(main, "WEB_USER", "")
    monkeypatch.setattr(main, "WEB_PASS", "")
    assert client.get("/api/settings").status_code == 401


def test_state_is_single_use(client, idp):
    (r, q) = login(client, idp)
    assert r.status_code == 302
    again = client.get("/auth/callback?" + urlencode({"code": "c0de", "state": q["state"][0]}))
    assert again.status_code == 403


@pytest.mark.parametrize("kw", [{"groups": ("users",)}, {"nonce": "evil"}, {"iss": "http://evil/"},
                                {"aud": "other"}, {"exp": 1}])
def test_bad_tokens_are_refused(client, idp, kw):
    r, _ = login(client, idp, **kw)
    assert r.status_code == 403 and "Set-Cookie" not in r.headers


def test_token_endpoint_error(client, idp):
    idp.token_status = 400
    r, _ = login(client, idp)
    assert r.status_code == 403


def test_from_env(monkeypatch, tmp_path):
    assert OIDC.from_env("EMBY_PRUNE", "c") is None
    monkeypatch.setenv("EMBY_PRUNE_OIDC_ISSUER", "https://idp/application/o/emby-prune/")
    with pytest.raises(OIDCError):
        OIDC.from_env("EMBY_PRUNE", "c")
    sf = tmp_path / "secret"
    sf.write_text("from-file\n")
    monkeypatch.setenv("EMBY_PRUNE_OIDC_CLIENT_ID", "emby-prune")
    monkeypatch.setenv("EMBY_PRUNE_OIDC_CLIENT_SECRET_FILE", str(sf))
    monkeypatch.setenv("EMBY_PRUNE_PUBLIC_URL", "https://emby-prune.example/")
    o = OIDC.from_env("EMBY_PRUNE", "c")
    assert o.client_secret == "from-file" and o.redirect_uri == "https://emby-prune.example/auth/callback"
