"""Deterministic repository packing for the first Corpus vertical slice."""

from __future__ import annotations

import os
import hashlib
import mailbox
import mimetypes
import re
import zipfile
from xml.etree import ElementTree
from email import policy
from email.parser import BytesParser
from dataclasses import asdict, dataclass
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PdfReadError


DEFAULT_IGNORED_DIRS = {
    ".git", ".venv", "node_modules", "dist", "build", "target", "__pycache__",
    ".cache", ".next", ".svelte-kit", ".turbo", ".pytest_cache", ".dracon", ".eve-chat", "coverage",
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
    source_type: str = "file"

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


def _private(path):
    return path == Path(os.getenv("CORPUS_CONNECTIONS", "~/.local/share/corpus/connections.json")).expanduser().resolve()


def _is_text_file(path: Path) -> bool:
    mime, _ = mimetypes.guess_type(path.name)
    return mime is None or mime.startswith("text/") or path.suffix.lower() in {
        ".md", ".rst", ".toml", ".yaml", ".yml", ".json", ".xml", ".ts", ".tsx",
        ".js", ".jsx", ".py", ".go", ".rs", ".java", ".rb", ".sh", ".sql",
    }


def _extract_docx(path: Path) -> str:
    with zipfile.ZipFile(path) as archive:
        xml = archive.read("word/document.xml")
    root = ElementTree.fromstring(xml)
    paragraphs: list[str] = []
    for paragraph in root.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p"):
        text = "".join(node.text or "" for node in paragraph.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t"))
        if text:
            paragraphs.append(text)
    return "\n".join(paragraphs)


def _extract_pptx(path: Path) -> str:
    texts: list[str] = []
    with zipfile.ZipFile(path) as archive:
        slide_names = sorted(name for name in archive.namelist() if name.startswith("ppt/slides/slide") and name.endswith(".xml"))
        for name in slide_names:
            root = ElementTree.fromstring(archive.read(name))
            texts.extend(
                node.text or "" for node in root.iter("{http://schemas.openxmlformats.org/drawingml/2006/main}t")
            )
    return "\n".join(text for text in texts if text)


def _extract_odt(path: Path) -> str:
    with zipfile.ZipFile(path) as archive:
        xml = archive.read("content.xml")
    root = ElementTree.fromstring(xml)
    namespace = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"
    paragraphs: list[str] = []
    for tag in ("p", "h"):
        paragraphs.extend(
            "".join(node.text or "" for node in element.iter())
            for element in root.iter(namespace + tag)
        )
    return "\n".join(text for text in paragraphs if text)


def _extract_rtf(path: Path) -> str:
    raw = path.read_text(encoding="latin-1")
    raw = raw.replace("\\par ", "\n").replace("\\line ", "\n")
    raw = re.sub(r"\\'[0-9a-fA-F]{2}", "", raw)
    raw = re.sub(r"\\[a-zA-Z]+-?\d* ?", "", raw)
    return re.sub(r"[{}]", "", raw).strip()


MAIL_SUFFIXES = {".eml", ".mbox", ".mailbox"}


def _excluded(path):
    return (path.is_symlink() or not path.is_file() or _private(path)
            or any(part in DEFAULT_IGNORED_DIRS or part.endswith(".egg-info") for part in path.parts))


def _mail_documents(root_path: Path, *, mixed=False) -> tuple[list[Document], list[str]]:
    documents: list[Document] = []
    ignored: list[str] = []
    seen_messages: set[str] = set()
    for path in sorted(root_path.rglob("*")):
        if mixed and path.suffix.lower() not in MAIL_SUFFIXES:
            continue
        if path.is_dir() or path.name.startswith("."):
            continue
        if _excluded(path):
            ignored.append(path.relative_to(root_path).as_posix())
            continue
        relative = path.relative_to(root_path).as_posix()
        messages: list[tuple[str, str]] = []
        try:
            if path.suffix.lower() == ".eml":
                message = BytesParser(policy=policy.default).parsebytes(path.read_bytes())
                body = message.get_body(preferencelist=("plain",))
                content = body.get_content() if body else str(message.get_payload())
                headers = f"Subject: {message.get('Subject', '')}\nFrom: {message.get('From', '')}\nDate: {message.get('Date', '')}\n\n"
                messages.append((message.get("Message-ID", "") or relative, headers + content))
            elif path.suffix.lower() in {".mbox", ".mailbox"}:
                for message in mailbox.mbox(path):
                    parsed = BytesParser(policy=policy.default).parsebytes(bytes(message))
                    body = parsed.get_body(preferencelist=("plain",))
                    content = body.get_content() if body else str(parsed.get_payload())
                    headers = f"Subject: {parsed.get('Subject', '')}\nFrom: {parsed.get('From', '')}\nDate: {parsed.get('Date', '')}\n\n"
                    messages.append((parsed.get("Message-ID", "") or hashlib.sha256(bytes(message)).hexdigest(), headers + content))
            else:
                ignored.append(relative)
                continue
        except (OSError, ValueError, UnicodeError):
            ignored.append(relative)
            continue
        for message_id, content in messages:
            key = message_id.strip() or hashlib.sha256(content.encode("utf-8", errors="replace")).hexdigest()
            if key in seen_messages:
                ignored.append(relative)
                continue
            seen_messages.add(key)
            normalized = "\n".join(line for line in content.splitlines() if not line.lstrip().startswith(">"))
            if not normalized.strip():
                ignored.append(relative)
                continue
            digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
            documents.append(Document(f"{relative}#{key}", normalized, digest, len(normalized.encode("utf-8")), "mail"))
    return documents, ignored


def pack_directory(root: str | Path, mode: str = "repo") -> PackResult:
    requested_root = Path(root).expanduser()
    if requested_root.is_symlink():
        raise ValueError(f"Scan root must not be a symlink: {root}")
    root_path = requested_root.resolve()
    if not root_path.is_dir():
        raise ValueError(f"Not a directory: {root}")
    if mode not in {"repo", "mail", "docs", "mixed"}:
        raise ValueError(f"Unknown scan mode: {mode}")

    if mode == "mail":
        documents, ignored = _mail_documents(root_path)
        return _build_result(root_path, documents, ignored, mode)

    documents: list[Document] = []
    ignored: list[str] = []
    if mode == "mixed":
        documents, ignored = _mail_documents(root_path, mixed=True)
    for path in sorted(root_path.rglob("*")):
        relative = path.relative_to(root_path).as_posix()
        if path.is_dir() or (mode == "mixed" and path.suffix.lower() in MAIL_SUFFIXES):
            continue
        if _excluded(path):
            ignored.append(relative)
            continue
        if mode in {"docs", "mixed"} and path.suffix.lower() == ".pdf":
            try:
                content = "\n\n".join(page.extract_text() or "" for page in PdfReader(path).pages)
            except (OSError, ValueError, PdfReadError):
                ignored.append(relative)
                continue
            if not content.strip():
                ignored.append(relative)
                continue
            digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
            documents.append(Document(relative, content, digest, len(content.encode("utf-8")), "document"))
            continue
        if mode in {"docs", "mixed"} and path.suffix.lower() == ".docx":
            try:
                content = _extract_docx(path)
            except (OSError, KeyError, ValueError, zipfile.BadZipFile):
                ignored.append(relative)
                continue
            if not content.strip():
                ignored.append(relative)
                continue
            digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
            documents.append(Document(relative, content, digest, len(content.encode("utf-8")), "document"))
            continue
        if mode in {"docs", "mixed"} and path.suffix.lower() == ".pptx":
            try:
                content = _extract_pptx(path)
            except (OSError, KeyError, ValueError, zipfile.BadZipFile):
                ignored.append(relative)
                continue
            if not content.strip():
                ignored.append(relative)
                continue
            digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
            documents.append(Document(relative, content, digest, len(content.encode("utf-8")), "document"))
            continue
        if mode in {"docs", "mixed"} and path.suffix.lower() == ".odt":
            try:
                content = _extract_odt(path)
            except (OSError, KeyError, ValueError, zipfile.BadZipFile):
                ignored.append(relative)
                continue
            if not content.strip():
                ignored.append(relative)
                continue
            digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
            documents.append(Document(relative, content, digest, len(content.encode("utf-8")), "document"))
            continue
        if mode in {"docs", "mixed"} and path.suffix.lower() == ".rtf":
            try:
                content = _extract_rtf(path)
            except (OSError, UnicodeError):
                ignored.append(relative)
                continue
            if not content.strip():
                ignored.append(relative)
                continue
            digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
            documents.append(Document(relative, content, digest, len(content.encode("utf-8")), "document"))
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
        documents.append(Document(relative, content, digest, len(content.encode("utf-8")), "document" if mode in {"docs", "mixed"} else "file"))

    if mode == "mixed":
        documents.sort(key=lambda d: d.path)
        ignored.sort()
    return _build_result(root_path, documents, ignored, mode)


def combine_packs(root: str, labeled_packs: list[tuple[str, PackResult]], mode: str = "all") -> PackResult:
    """Combine multiple packed sources into one non-colliding corpus."""
    documents: list[Document] = []
    ignored: list[str] = []
    used_prefixes: dict[str, int] = {}
    for raw_label, pack in labeled_packs:
        clean = re.sub(r"[^a-zA-Z0-9._-]+", "-", raw_label.strip()).strip("-") or "source"
        count = used_prefixes.get(clean, 0) + 1
        used_prefixes[clean] = count
        prefix = clean if count == 1 else f"{clean}-{count}"
        for doc in pack.documents:
            documents.append(Document(f"{prefix}/{doc.path}", doc.content, doc.sha256, doc.bytes, doc.source_type))
        for item in pack.ignored:
            ignored.append(f"{prefix}/{item}")
    documents.sort(key=lambda doc: doc.path)
    ignored.sort()
    return _build_result(root, documents, ignored, mode)


def _build_result(root_path: str | Path, documents: list[Document], ignored: list[str], mode: str) -> PackResult:
    body = "\n\n".join(f"===== FILE: {doc.path} =====\n{doc.content}" for doc in documents)
    prompt = (
        f"Analyze the complete {mode} corpus below. Report contradictions, stale information, "
        "incomplete changes, risks, and useful cross-file connections. Return findings "
        "with exact file paths and evidence.\n\n" + body
    )
    fingerprint_input = "\n".join(f"{doc.path}\0{doc.sha256}" for doc in documents)
    fingerprint = hashlib.sha256(fingerprint_input.encode()).hexdigest()
    return PackResult(
        str(root_path), tuple(documents), tuple(ignored), max(1, (len(prompt) + 3) // 4), fingerprint, prompt
    )
