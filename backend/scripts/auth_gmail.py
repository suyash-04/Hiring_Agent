"""One-command OAuth2 helper to authorize Gmail REST API (least-privilege gmail.send scope)."""

import json
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import httpx

from backend.app.core.config import get_settings

SCOPES = ["https://www.googleapis.com/auth/gmail.send"]
REDIRECT_PORT = 8765
REDIRECT_URI = f"http://localhost:{REDIRECT_PORT}"


def main() -> None:
    settings = get_settings()
    creds_path = Path(settings.gmail_credentials_file)
    token_path = Path(settings.gmail_token_file)

    if not creds_path.exists():
        raise SystemExit(f"Credentials file not found: {creds_path}")

    raw = json.loads(creds_path.read_text(encoding="utf-8"))
    client_cfg = raw.get("installed") or raw.get("web")
    if not client_cfg:
        raise SystemExit("Invalid Google OAuth client JSON (expected 'installed' or 'web' key).")

    client_id = client_cfg["client_id"]
    client_secret = client_cfg["client_secret"]
    auth_uri = client_cfg.get("auth_uri", "https://accounts.google.com/o/oauth2/auth")
    token_uri = client_cfg.get("token_uri", "https://oauth2.googleapis.com/token")

    auth_params = urllib.parse.urlencode(
        {
            "client_id": client_id,
            "redirect_uri": REDIRECT_URI,
            "response_type": "code",
            "scope": " ".join(SCOPES),
            "access_type": "offline",
            "prompt": "consent",
        }
    )
    auth_url = f"{auth_uri}?{auth_params}"
    auth_code_holder: dict[str, str] = {}

    class CallbackHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            parsed = urllib.parse.urlparse(self.path)
            qs = urllib.parse.parse_qs(parsed.query)
            if "code" in qs:
                auth_code_holder["code"] = qs["code"][0]
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.end_headers()
                self.wfile.write(
                    b"<h2>Gmail authorized!</h2><p>You can close this tab and return to Hiring AI.</p>"
                )
            else:
                self.send_response(400)
                self.end_headers()
                self.wfile.write(b"Authorization failed or cancelled.")

        def log_message(self, format: str, *args: object) -> None:
            return

    server = HTTPServer(("127.0.0.1", REDIRECT_PORT), CallbackHandler)
    print(f"\nOpening browser for Gmail authorization...\nIf it doesn't open, visit:\n{auth_url}\n")
    webbrowser.open(auth_url)
    server.handle_request()
    server.server_close()

    code = auth_code_holder.get("code")
    if not code:
        raise SystemExit("No authorization code received.")

    resp = httpx.post(
        token_uri,
        data={
            "code": code,
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uri": REDIRECT_URI,
            "grant_type": "authorization_code",
        },
        timeout=20.0,
    )
    resp.raise_for_status()
    tokens = resp.json()

    saved = {
        "token": tokens["access_token"],
        "refresh_token": tokens.get("refresh_token"),
        "token_uri": token_uri,
        "client_id": client_id,
        "client_secret": client_secret,
        "scopes": SCOPES,
    }
    token_path.write_text(json.dumps(saved, indent=2), encoding="utf-8")
    print(f"\nSaved fresh Gmail OAuth token to {token_path}!")


if __name__ == "__main__":
    main()
