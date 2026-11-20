"""Browser sign-in for a CLI: OAuth 2 Authorization Code + PKCE over a loopback redirect.

Follows https://yoto.dev/authentication/headless-cli-auth.md. Requires a *public*
client in the Yoto developer dashboard with REDIRECT_URI registered. Tokens are
stored in the per-user state dir (never in the repo); refresh tokens are
single-use, so every refresh rewrites the file.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

from otoy.config import user_state_dir
from otoy.yoto.http import request_json

AUTHORIZE_URL = "https://login.yotoplay.com/authorize"
TOKEN_URL = "https://login.yotoplay.com/oauth/token"
AUDIENCE = "https://api.yotoplay.com"
REDIRECT_PORT = 8787
REDIRECT_URI = f"http://127.0.0.1:{REDIRECT_PORT}/callback"
# user:content:manage covers creating playlists and (via user:icons:manage) icon uploads.
# Keep in sync with the scope table in README "Yoto setup": the dashboard app must allow these.
SCOPES = "user:content:manage offline_access"
LOGIN_TIMEOUT_S = 300


def token_path() -> Path:
    return user_state_dir() / "tokens.json"


def login(client_id: str) -> dict:
    verifier = secrets.token_urlsafe(64)
    challenge = _b64url(hashlib.sha256(verifier.encode()).digest())
    state = secrets.token_urlsafe(16)
    url = AUTHORIZE_URL + "?" + urlencode({
        "audience": AUDIENCE,
        "scope": SCOPES,
        "response_type": "code",
        "client_id": client_id,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "redirect_uri": REDIRECT_URI,
        "state": state,
    })

    code = _wait_for_code(url, state)
    tokens = request_json("POST", TOKEN_URL, form={
        "grant_type": "authorization_code",
        "client_id": client_id,
        "code_verifier": verifier,
        "code": code,
        "redirect_uri": REDIRECT_URI,
    })
    _save(client_id, tokens)
    print(f"Signed in. Tokens saved to {token_path()}")
    return tokens


def access_token(client_id: str) -> str:
    """A valid access token, refreshing (and re-saving) if the stored one is near expiry."""
    path = token_path()
    if not path.exists():
        raise SystemExit("Not signed in to Yoto. Run `otoy login` first.")
    stored = json.loads(path.read_text("utf-8"))
    if stored.get("client_id") != client_id:
        raise SystemExit("Stored tokens belong to a different client id. Run `otoy login` again.")
    if not _expiring(stored["access_token"]):
        return stored["access_token"]
    tokens = request_json("POST", TOKEN_URL, form={
        "grant_type": "refresh_token",
        "client_id": client_id,
        "refresh_token": stored["refresh_token"],
    })
    tokens.setdefault("refresh_token", stored["refresh_token"])
    _save(client_id, tokens)
    return tokens["access_token"]


def logout() -> None:
    token_path().unlink(missing_ok=True)


def _wait_for_code(url: str, state: str) -> str:
    result: dict[str, str] = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802 (stdlib naming)
            parsed = urlparse(self.path)
            if parsed.path != "/callback":
                self.send_error(404)
                return
            query = {k: v[0] for k, v in parse_qs(parsed.query).items()}
            ok = query.get("state") == state and "code" in query
            result.update(query if ok else {"error": query.get("error_description") or query.get("error") or "state mismatch"})
            self.send_response(200 if ok else 400)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"Signed in. You can close this tab and return to the terminal." if ok
                             else b"Sign-in failed. Check the terminal.")

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", REDIRECT_PORT), Handler)
    server.timeout = 1
    print("Opening your browser to sign in to Yoto. If it doesn't open, visit:\n" + url)
    threading.Thread(target=webbrowser.open, args=(url,), daemon=True).start()
    deadline = time.monotonic() + LOGIN_TIMEOUT_S
    try:
        while not result and time.monotonic() < deadline:
            server.handle_request()
    finally:
        server.server_close()
    if "code" not in result:
        raise SystemExit(f"Sign-in failed: {result.get('error', 'timed out')}")
    return result["code"]


def _save(client_id: str, tokens: dict) -> None:
    path = token_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {"client_id": client_id, "access_token": tokens["access_token"],
            "refresh_token": tokens.get("refresh_token")}
    path.write_text(json.dumps(data, indent=2), "utf-8")
    if os.name == "posix":
        path.chmod(0o600)


def _expiring(token: str, margin_s: int = 60) -> bool:
    try:
        payload = token.split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        return claims["exp"] < time.time() + margin_s
    except (IndexError, KeyError, ValueError):
        return True


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()
