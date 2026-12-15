"""Small local OAuth broker for read-only source connections."""

from __future__ import annotations

import json
import os
import tempfile
import threading
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Provider:
    id: str
    name: str
    authorize_url: str
    token_url: str
    scopes: tuple[str, ...]
    client_id_env: str
    client_secret_env: str


PROVIDERS = (
    Provider("github", "GitHub", "https://github.com/login/oauth/authorize", "https://github.com/login/oauth/access_token", (), "CORPUS_GITHUB_CLIENT_ID", "CORPUS_GITHUB_CLIENT_SECRET"),
    Provider("google", "Google Drive + Gmail", "https://accounts.google.com/o/oauth2/v2/auth", "https://oauth2.googleapis.com/token", ("https://www.googleapis.com/auth/drive.readonly", "https://www.googleapis.com/auth/gmail.readonly"), "CORPUS_GOOGLE_CLIENT_ID", "CORPUS_GOOGLE_CLIENT_SECRET"),
    Provider("slack", "Slack", "https://slack.com/oauth/v2/authorize", "https://slack.com/api/oauth.v2.access", ("team:read",), "CORPUS_SLACK_CLIENT_ID", "CORPUS_SLACK_CLIENT_SECRET"),
    Provider("microsoft", "Microsoft 365", "https://login.microsoftonline.com/common/oauth2/v2.0/authorize", "https://login.microsoftonline.com/common/oauth2/v2.0/token", ("User.Read",), "CORPUS_MICROSOFT_CLIENT_ID", "CORPUS_MICROSOFT_CLIENT_SECRET"),
    Provider("dropbox", "Dropbox", "https://www.dropbox.com/oauth2/authorize", "https://api.dropboxapi.com/oauth2/token", ("account_info.read",), "CORPUS_DROPBOX_CLIENT_ID", "CORPUS_DROPBOX_CLIENT_SECRET"),
)
PROVIDER_MAP = {provider.id: provider for provider in PROVIDERS}


def redirect_uri(provider: str) -> str:
    base = os.environ.get("CORPUS_PUBLIC_URL", "http://127.0.0.1:" + os.getenv("CORPUS_PORT", "8787")).rstrip("/")
    return f"{base}/oauth/{provider}/callback"


class ConnectionStore:
    def __init__(self, path: str | Path | None = None):
        self.path = Path(path or os.environ.get("CORPUS_CONNECTIONS", "~/.local/share/corpus/connections.json")).expanduser()
        self.lock = threading.RLock()

    def _read(self):
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
        except (OSError, ValueError) as exc:
            raise ValueError("Cannot read the local connection store. Check its permissions and JSON.") from exc
        if not isinstance(data, dict) or any(
            not isinstance(entry, dict) or not isinstance(entry.get("access_token"), str)
            or not isinstance(entry.get("expires_at", 0), (int, float))
            for entry in data.values()
        ):
            raise ValueError("Invalid local connection store. Check its format.")
        return data

    def _write(self, saved):
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w", dir=self.path.parent, delete=False) as f:
            json.dump(saved, f)
        Path(f.name).replace(self.path)

    def statuses(self):
        saved = self._read()
        result = []
        for p in PROVIDERS:
            info = saved.get(p.id, {})
            expired = bool(info.get("expires_at") and info["expires_at"] <= time.time())
            result.append(dict(id=p.id, name=p.name, configured=bool(os.getenv(p.client_id_env)
                               and os.getenv(p.client_secret_env)), connected=bool(info.get("access_token")) and not expired,
                               expired=expired, callback=redirect_uri(p.id), client_id_env=p.client_id_env,
                               client_secret_env=p.client_secret_env, connected_at=info.get("connected_at")))
        return result

    def token(self, provider):
        info = self._read().get(provider, {})
        if not info.get("access_token") or info.get("expires_at", float("inf")) <= time.time():
            raise ValueError("Sign in again through Connections.")
        return info["access_token"]

    def save(self, provider, token):
        with self.lock:
            saved = self._read()
            entry = {"access_token": token["access_token"], "connected_at": int(time.time())}
            if token.get("expires_in"):
                entry["expires_at"] = time.time() + int(token["expires_in"])
            saved[provider] = entry
            self._write(saved)

    def remove(self, provider):
        with self.lock:
            saved = self._read()
            saved.pop(provider, None)
            self._write(saved)


def authorize_url(provider: Provider, state: str) -> str:
    client_id = os.environ.get(provider.client_id_env)
    if not client_id or not os.getenv(provider.client_secret_env):
        raise ValueError(f"{provider.name} OAuth is not configured. Set {provider.client_id_env} and {provider.client_secret_env}.")
    params = {"client_id": client_id, "redirect_uri": redirect_uri(provider.id), "response_type": "code", "state": state, "scope": " ".join(provider.scopes)}
    if not provider.scopes:
        params.pop("scope")
    if provider.id == "slack" and not redirect_uri(provider.id).startswith("https://"):
        raise ValueError("Slack requires an HTTPS callback. Configure CORPUS_PUBLIC_URL.")
    if provider.id == "google":
        params["prompt"] = "select_account consent"
    if provider.id == "microsoft":
        params["response_mode"] = "query"
    return provider.authorize_url + "?" + urllib.parse.urlencode(params)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(request, limit=8_000_000, timeout=12):
    cert = os.getenv("SSL_CERT_FILE") or "/etc/ssl/certs/ca-certificates.crt"
    context = ssl.create_default_context(cafile=cert if Path(cert).is_file() else None)
    opener = urllib.request.build_opener(NoRedirect(), urllib.request.HTTPSHandler(context=context))
    try:
        with opener.open(request, timeout=timeout) as response:
            data = response.read(limit + 1)
    except urllib.error.HTTPError as exc:
        raise ValueError(f"Provider returned HTTP {exc.code}. Check access and sign in again.") from exc
    except OSError as exc:
        raise ValueError("Could not reach the provider.") from exc
    if len(data) > limit:
        raise ValueError("Provider response too large. Narrow the selection.")
    return data


def exchange_code(provider: Provider, code: str) -> dict[str, object]:
    client_id = os.environ.get(provider.client_id_env)
    client_secret = os.environ.get(provider.client_secret_env)
    if not client_id or not client_secret:
        raise ValueError(f"{provider.name} OAuth credentials are not configured")
    data = urllib.parse.urlencode({"client_id": client_id, "client_secret": client_secret, "code": code, "redirect_uri": redirect_uri(provider.id), "grant_type": "authorization_code"}).encode()
    request = urllib.request.Request(provider.token_url, data=data, headers={"Accept": "application/json", "Content-Type": "application/x-www-form-urlencoded"})
    payload = json.loads(fetch(request))
    if not isinstance(payload, dict) or not payload.get("access_token"):
        raise ValueError("No access token returned.")
    if provider.id == "google" and not set(provider.scopes).issubset(payload.get("scope", "").split()):
        raise ValueError("Both Drive and Gmail permissions are required.")
    return payload
