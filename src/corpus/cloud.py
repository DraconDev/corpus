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
GITHUB_CONTEXT_BYTES = 14_000_000


def _eligible_github_blob(item: dict) -> bool:
    path = Path(item["path"])
    return not (
        item.get("type") != "blob"
        or item.get("mode") == "120000"
        or DEFAULT_IGNORED_DIRS.intersection(path.parts)
        or path.name in DEFAULT_IGNORED_NAMES
        or path.name.startswith(".env")
        or path.suffix.lower() in DEFAULT_IGNORED_SUFFIXES
        or not _is_text_file(path)
    )


def _pack_github_repo(
    get,
    write,
    selection: str,
    *,
    prefix: str = "",
    max_files: int = 400,
    budget_bytes: int = GITHUB_CONTEXT_BYTES,
    used_bytes: int = 0,
    ignore_truncated: bool = False,
) -> tuple[int, list[str]]:
    api = "https://api.github.com/repos/" + selection
    branch = get(api)["default_branch"]
    tree = get(api + "/git/trees/" + quote(branch, safe=""), recursive=1)
    if tree.get("truncated"):
        if ignore_truncated:
            return used_bytes, [f"{prefix}(repository tree truncated)"]
        raise ValueError("Repository tree is too large to preview.")
    skipped: list[str] = []
    count = 0
    for item in tree.get("tree", []):
        if not _eligible_github_blob(item):
            continue
        blob_size = int(item.get("size") or 0)
        if blob_size > 512_000:
            skipped.append(f"{prefix}{item['path']} (>512 KB)")
            continue
        if count >= max_files or (used_bytes + blob_size > budget_bytes and used_bytes > 0):
            skipped.append(f"{prefix}{item['path']} (context budget)")
            break
        payload = get(api + "/git/blobs/" + quote(item["sha"], safe=""))
        raw = base64.b64decode(payload["content"])
        if used_bytes + len(raw) > budget_bytes and used_bytes > 0:
            skipped.append(f"{prefix}{item['path']} (context budget)")
            break
        write(f"{prefix}{item['path']}", raw)
        used_bytes += len(raw)
        count += 1
    return used_bytes, skipped


def snapshot(mode, selection, token):
    def get(url, raw=False, **params):
        data = fetch(Request(url + "?" + urlencode(params), headers={"Authorization": "Bearer " + token}))
        return data if raw else json.loads(data)

    extra_ignored: list[str] = []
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
            if selection == "*":
                repos = list_github_repos(token, per_page=100)
                if not repos:
                    raise ValueError("No accessible GitHub repositories found.")
                used_bytes = 0
                for repo in repos[:40]:
                    if used_bytes >= GITHUB_CONTEXT_BYTES:
                        extra_ignored.append(f"{repo['full_name']}/ (context budget)")
                        continue
                    try:
                        used_bytes, skipped = _pack_github_repo(
                            get,
                            write,
                            repo["full_name"],
                            prefix=f"{repo['full_name']}/",
                            max_files=150,
                            budget_bytes=GITHUB_CONTEXT_BYTES,
                            used_bytes=used_bytes,
                            ignore_truncated=True,
                        )
                        extra_ignored.extend(skipped)
                    except ValueError as exc:
                        extra_ignored.append(f"{repo['full_name']}/ ({exc})")
            else:
                if not re.fullmatch(r"[\w-]+/[\w.-]+", selection) or selection.split("/")[1] in {".", ".."}:
                    raise ValueError("Enter owner/repository or * for all repositories.")
                _, extra_ignored = _pack_github_repo(get, write, selection)
            local_mode = "repo"
        pack = pack_directory(root, local_mode)
        if extra_ignored:
            pack = replace(pack, ignored=pack.ignored + tuple(extra_ignored))
        return replace(pack, root=f"{mode}://{selection}")


def list_github_repos(token: str, per_page: int = 100) -> list[dict[str, object]]:
    """List repositories accessible to the connected GitHub token."""
    headers = {"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json"}
    try:
        raw = json.loads(fetch(Request(f"https://api.github.com/user/repos?sort=updated&per_page={per_page}", headers=headers)))
        items = raw if isinstance(raw, list) else []
    except ValueError:
        raw = json.loads(fetch(Request(f"https://api.github.com/installation/repositories?per_page={per_page}", headers=headers)))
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
    )))
    files = raw.get("files", []) if isinstance(raw, dict) else []
    return [
        {"id": str(item["id"]), "name": str(item.get("name") or item["id"])}
        for item in files
        if isinstance(item, dict) and item.get("id")
    ]
