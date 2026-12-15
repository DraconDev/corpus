"""Read a bounded provider selection into a transient local packing directory."""
import base64
import json
import re
import tempfile
from dataclasses import replace
from pathlib import Path
from urllib.parse import quote, urlencode
from urllib.request import Request

from .oauth import fetch
from .packer import pack_directory, DEFAULT_IGNORED_DIRS, DEFAULT_IGNORED_NAMES, DEFAULT_IGNORED_SUFFIXES, _is_text_file

PROVIDERS = {"github": "github", "gmail": "google", "drive": "google"}


def snapshot(mode, selection, token):
    def get(url, raw=False, **params):
        data = fetch(Request(url + "?" + urlencode(params), headers={"Authorization": "Bearer " + token}))
        return data if raw else json.loads(data)

    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        total = 0

        def write(name, data):
            nonlocal total
            total += len(data)
            if total > 32_000_000:
                raise ValueError("Selection exceeds 32 MB. Choose a smaller source.")
            if any(part in {"", ".", ".."} for part in name.split("/")) or "\\" in name:
                raise ValueError("Unsupported provider filename.")
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)

        if mode == "gmail":
            api = "https://gmail.googleapis.com/gmail/v1/users/me/messages"
            page = get(api, q=selection, maxResults=50)
            for item in page.get("messages", []):
                mid = item["id"]
                payload = get(api + "/" + quote(mid, safe=""), format="raw")
                write(mid + ".eml", base64.urlsafe_b64decode(payload["raw"] + "==="))
            local_mode = "mail"
        elif mode == "drive":
            if not re.fullmatch(r"[\w-]+", selection):
                raise ValueError("Enter a Drive folder ID.")
            api = "https://www.googleapis.com/drive/v3/files"
            page = get(api, q=f"'{selection}' in parents and trashed=false", pageSize=50,
                       fields="nextPageToken,files(id,name,mimeType)", orderBy="name")
            for item in page.get("files", []):
                kind = item["mimeType"]
                url = api + "/" + quote(item["id"], safe="")
                name = item["id"] + "-" + item["name"].replace("/", "_")
                if kind == "application/vnd.google-apps.document":
                    write(name + ".txt", get(url + "/export", True, mimeType="text/plain"))
                elif kind.startswith("text/") or kind in {"application/json", "application/xml"}:
                    if item["name"] not in DEFAULT_IGNORED_NAMES and not item["name"].startswith(".env"):
                        write(name + ".txt", get(url, True, alt="media"))
            local_mode = "docs"
        else:
            if not re.fullmatch(r"[\w-]+/[\w.-]+", selection) or selection.split("/")[1] in {".", ".."}:
                raise ValueError("Enter owner/repository.")
            api = "https://api.github.com/repos/" + selection
            branch = get(api)["default_branch"]
            tree = get(api + "/git/trees/" + quote(branch, safe=""), recursive=1)
            if tree.get("truncated"):
                raise ValueError("Repository tree is too large to preview.")
            count = 0
            for item in tree["tree"]:
                path = Path(item["path"])
                if (item["type"] != "blob" or item["mode"] == "120000" or
                        DEFAULT_IGNORED_DIRS.intersection(path.parts) or path.name in DEFAULT_IGNORED_NAMES
                        or path.name.startswith(".env") or path.suffix.lower() in DEFAULT_IGNORED_SUFFIXES
                        or not _is_text_file(path)):
                    continue
                payload = get(api + "/git/blobs/" + quote(item["sha"], safe=""))
                write(item["path"], base64.b64decode(payload["content"]))
                count += 1
                if count >= 100:
                    break
            local_mode = "repo"
        pack = pack_directory(root, local_mode)
        return replace(pack, root=f"{mode}://{selection}")


def list_github_repos(token: str) -> list[dict[str, object]]:
    """List repositories accessible to the connected GitHub token."""
    headers = {"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json"}
    try:
        raw = json.loads(fetch(Request("https://api.github.com/user/repos?sort=updated&per_page=30", headers=headers), timeout=8))
        items = raw if isinstance(raw, list) else []
    except ValueError:
        raw = json.loads(fetch(Request("https://api.github.com/installation/repositories?per_page=30", headers=headers), timeout=8))
        items = raw.get("repositories", []) if isinstance(raw, dict) else []
    return [
        {
            "full_name": str(repo["full_name"]),
            "private": bool(repo.get("private")),
            "default_branch": str(repo.get("default_branch") or "main"),
            "description": str(repo.get("description") or ""),
        }
        for repo in items
        if isinstance(repo, dict) and repo.get("full_name")
    ]


def list_drive_folders(token: str) -> list[dict[str, str]]:
    """List recent Google Drive folders accessible to the connected account."""
    query = urlencode({
        "q": "mimeType='application/vnd.google-apps.folder' and trashed=false",
        "pageSize": 30,
        "fields": "files(id,name)",
        "orderBy": "modifiedTime desc",
    })
    raw = json.loads(fetch(Request(
        "https://www.googleapis.com/drive/v3/files?" + query,
        headers={"Authorization": "Bearer " + token},
    ), timeout=8))
    files = raw.get("files", []) if isinstance(raw, dict) else []
    return [
        {"id": str(item["id"]), "name": str(item.get("name") or item["id"])}
        for item in files
        if isinstance(item, dict) and item.get("id")
    ]
