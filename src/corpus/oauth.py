"""Small local OAuth broker for read-only source connections."""

from __future__ import annotations

import json
import os
import secrets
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
    Provider("github", "GitHub", "https://github.com/login/oauth/authorize", "https://github.com/login/oauth/access_token", ("read:user", "user:email", "repo"), "CORPUS_GITHUB_CLIENT_ID", "CORPUS_GITHUB_CLIENT_SECRET"),
    Provider("google", "Google Drive + Gmail", "https://accounts.google.com/o/oauth2/v2/auth", "https://oauth2.googleapis.com/token", ("openid", "email", "profile", "https://www.googleapis.com/auth/drive.readonly", "https://www.googleapis.com/auth/gmail.readonly"), "CORPUS_GOOGLE_CLIENT_ID", "CORPUS_GOOGLE_CLIENT_SECRET"),
    Provider("slack", "Slack", "https://slack.com/oauth/v2/authorize", "https://slack.com/api/oauth.v2.access", ("channels:read", "channels:history", "groups:read", "groups:history", "files:read", "users:read"), "CORPUS_SLACK_CLIENT_ID", "CORPUS_SLACK_CLIENT_SECRET"),
    Provider("microsoft", "Microsoft 365", "https://login.microsoftonline.com/common/oauth2/v2.0/authorize", "https://login.microsoftonline.com/common/oauth2/v2.0/token", ("openid", "email", "profile", "offline_access", "Files.Read.All", "Mail.Read"), "CORPUS_MICROSOFT_CLIENT_ID", "CORPUS_MICROSOFT_CLIENT_SECRET"),
    Provider("dropbox", "Dropbox", "https://www.dropbox.com/oauth2/authorize", "https://api.dropboxapi.com/oauth2/token", ("account_info.read", "files.metadata.read", "files.content.read"), "CORPUS_DROPBOX_CLIENT_ID", "CORPUS_DROPBOX_CLIENT_SECRET"),
)
PROVIDER_MAP = {provider.id: provider for provider in PROVIDERS}


def redirect_uri(provider: str) -> str:
    base = os.environ.get("CORPUS_PUBLIC_URL", "http://127.0.0.1:8787").rstrip("/")
    return f"{base}/oauth/{provider}/callback"


class ConnectionStore:
    def __init__(self, path: str | Path | None = None):
        self.path = Path(path or os.environ.get("CORPUS_CONNECTIONS", "~/.local/share/corpus/connections.json")).expanduser()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.parent.chmod(0o700)

    def _read(self) -> dict[str, object]:
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def statuses(self) -> list[dict[str, object]]:
        saved = self._read()
        return [{"id": provider.id, "name": provider.name,
                 "configured": bool(os.environ.get(provider.client_id_env) and os.environ.get(provider.client_secret_env)),
                 "connected": provider.id in saved,
                 "connected_at": saved.get(provider.id, {}).get("connected_at") if isinstance(saved.get(provider.id), dict) else None}
                for provider in PROVIDERS]

    def save(self, provider: str, token: dict[str, object]) -> None:
        saved = self._read()
        saved[provider] = token | {"connected_at": int(time.time())}
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(saved, indent=2), encoding="utf-8")
        temporary.chmod(0o600)
        temporary.replace(self.path)
        self.path.chmod(0o600)

    def remove(self, provider: str) -> None:
        saved = self._read()
        saved.pop(provider, None)
        self.path.write_text(json.dumps(saved, indent=2), encoding="utf-8")
        self.path.chmod(0o600)


def authorize_url(provider: Provider, state: str) -> str:
    client_id = os.environ.get(provider.client_id_env)
    if not client_id:
        raise ValueError(f"{provider.name} OAuth is not configured. Set {provider.client_id_env} and {provider.client_secret_env}.")
    params = {"client_id": client_id, "redirect_uri": redirect_uri(provider.id), "response_type": "code", "state": state, "scope": " ".join(provider.scopes)}
    if provider.id == "google":
        params.update({"access_type": "offline", "prompt": "consent"})
    if provider.id == "microsoft":
        params["response_mode"] = "query"
    return provider.authorize_url + "?" + urllib.parse.urlencode(params)


def exchange_code(provider: Provider, code: str) -> dict[str, object]:
    client_id = os.environ.get(provider.client_id_env)
    client_secret = os.environ.get(provider.client_secret_env)
    if not client_id or not client_secret:
        raise ValueError(f"{provider.name} OAuth credentials are not configured")
    data = urllib.parse.urlencode({"client_id": client_id, "client_secret": client_secret, "code": code, "redirect_uri": redirect_uri(provider.id), "grant_type": "authorization_code"}).encode()
    request = urllib.request.Request(provider.token_url, data=data, headers={"Accept": "application/json", "Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"{provider.name} token exchange failed with HTTP {exc.code}") from exc
    if not isinstance(payload, dict) or not payload.get("access_token"):
        raise RuntimeError(f"{provider.name} did not return an access token")
    return payload
