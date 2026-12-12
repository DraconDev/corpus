"""Deterministic repository packing for the first Corpus vertical slice."""

from __future__ import annotations

import hashlib
import mimetypes
from dataclasses import asdict, dataclass
from pathlib import Path


DEFAULT_IGNORED_DIRS = {
    ".git", ".venv", "node_modules", "dist", "build", "target", "__pycache__",
    ".cache", ".next", ".svelte-kit", ".turbo", "coverage",
}
DEFAULT_IGNORED_SUFFIXES = {
    ".7z", ".a", ".avi", ".bin", ".bmp", ".class", ".db", ".dll", ".dylib",
    ".exe", ".gif", ".gz", ".ico", ".jar", ".jpeg", ".jpg", ".lock", ".mov",
    ".mp3", ".mp4", ".o", ".pdf", ".png", ".pyc", ".so", ".sqlite", ".tar",
    ".tgz", ".tif", ".tiff", ".wasm", ".wav", ".webp", ".zip",
}
DEFAULT_IGNORED_NAMES = {".env", ".env.local", ".env.production", "credentials.json"}


@dataclass(frozen=True)
class Document:
    path: str
    content: str
    sha256: str
    bytes: int

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class PackResult:
    root: str
    documents: tuple[Document, ...]
    ignored: tuple[str, ...]
    token_estimate: int
    fingerprint: str
    prompt: str

    def to_dict(self) -> dict[str, object]:
        return {
            "root": self.root,
            "documents": [document.to_dict() for document in self.documents],
            "ignored": list(self.ignored),
            "token_estimate": self.token_estimate,
            "fingerprint": self.fingerprint,
            "prompt": self.prompt,
        }


def _is_text_file(path: Path) -> bool:
    mime, _ = mimetypes.guess_type(path.name)
    return mime is None or mime.startswith("text/") or path.suffix.lower() in {
        ".md", ".rst", ".toml", ".yaml", ".yml", ".json", ".xml", ".ts", ".tsx",
        ".js", ".jsx", ".py", ".go", ".rs", ".java", ".rb", ".sh", ".sql",
    }


def pack_directory(root: str | Path) -> PackResult:
    root_path = Path(root).expanduser().resolve()
    if not root_path.is_dir():
        raise ValueError(f"Not a directory: {root}")

    documents: list[Document] = []
    ignored: list[str] = []
    for path in sorted(root_path.rglob("*")):
        relative = path.relative_to(root_path).as_posix()
        if path.is_dir():
            continue
        if any(part in DEFAULT_IGNORED_DIRS for part in path.parts):
            ignored.append(relative)
            continue
        if path.name in DEFAULT_IGNORED_NAMES or path.suffix.lower() in DEFAULT_IGNORED_SUFFIXES:
            ignored.append(relative)
            continue
        if not _is_text_file(path):
            ignored.append(relative)
            continue
        try:
            content = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            ignored.append(relative)
            continue
        digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
        documents.append(Document(relative, content, digest, len(content.encode("utf-8"))))

    body = "\n\n".join(f"===== FILE: {doc.path} =====\n{doc.content}" for doc in documents)
    prompt = (
        "Analyze the complete corpus below. Report contradictions, stale information, "
        "incomplete changes, risks, and useful cross-file connections. Return findings "
        "with exact file paths and evidence.\n\n" + body
    )
    fingerprint_input = "\n".join(f"{doc.path}\0{doc.sha256}" for doc in documents)
    fingerprint = hashlib.sha256(fingerprint_input.encode()).hexdigest()
    return PackResult(
        str(root_path), tuple(documents), tuple(ignored), max(1, (len(prompt) + 3) // 4), fingerprint, prompt
    )
