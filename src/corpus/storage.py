"""Local SQLite persistence for scan metadata and findings."""

from __future__ import annotations

import json
import os
import secrets
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from .analysis import Finding
from .packer import PackResult


@dataclass(frozen=True)
class ScanRecord:
    id: int
    root: str
    mode: str
    fingerprint: str
    token_estimate: int
    created_at: str
    documents: tuple[dict[str, object], ...]
    findings: tuple[Finding, ...]
    usage: dict | None = None


def default_database_path() -> Path:
    configured = os.environ.get("CORPUS_DB")
    if configured:
        return Path(configured).expanduser()
    return Path.home() / ".local" / "share" / "corpus" / "scans.sqlite3"


class ScanStore:
    def __init__(self, database_path: str | Path | None = None) -> None:
        self.database_path = Path(database_path) if database_path else default_database_path()
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS scans (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    root TEXT NOT NULL,
                    mode TEXT NOT NULL DEFAULT 'repo',
                    fingerprint TEXT NOT NULL,
                    token_estimate INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    documents_json TEXT NOT NULL,
                    findings_json TEXT NOT NULL
                )
            """)
            columns = {row["name"] for row in connection.execute("PRAGMA table_info(scans)")}
            if "usage_json" not in columns:
                connection.execute("ALTER TABLE scans ADD COLUMN usage_json TEXT")
            if "mode" not in columns:
                connection.execute("ALTER TABLE scans ADD COLUMN mode TEXT NOT NULL DEFAULT 'repo'")
            connection.execute("""
                CREATE TABLE IF NOT EXISTS projects (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    sources_json TEXT NOT NULL DEFAULT '[]',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def latest_for_root(self, root: str, mode: str = "repo") -> ScanRecord | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM scans WHERE root = ? AND mode = ? ORDER BY id DESC LIMIT 1", (root, mode)
            ).fetchone()
        return self._record(row) if row else None

    def report_pair(self, root: str, mode: str, scan_id: int):
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM scans WHERE root = ? AND mode = ? AND id <= ? ORDER BY id DESC LIMIT 2",
                (root, mode, scan_id),
            ).fetchall()
        if not rows or rows[0]["id"] != scan_id:
            return None
        return self._record(rows[0]), self._record(rows[1]) if len(rows) == 2 else None

    def history_for_root(self, root: str, mode: str = "repo") -> list[dict[str, object]]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT id, mode, fingerprint, token_estimate, created_at FROM scans WHERE root = ? AND mode = ? ORDER BY id DESC",
                (root, mode),
            ).fetchall()
        return [dict(row) for row in rows]

    def recent_scans(self, limit: int = 8) -> list[dict[str, object]]:
        """Return the latest saved scan summary for each scanned source."""
        with self._connect() as connection:
            rows = connection.execute(
                """SELECT id, root, mode, fingerprint, token_estimate, created_at,
                          documents_json, findings_json, usage_json
                   FROM scans ORDER BY id DESC LIMIT ?""",
                (max(limit * 5, 40),),
            ).fetchall()
        seen: set[tuple[str, str]] = set()
        recent: list[dict[str, object]] = []
        for row in rows:
            key = (str(row["root"]), str(row["mode"]))
            if key in seen:
                continue
            seen.add(key)
            recent.append({
                "id": row["id"],
                "root": row["root"],
                "mode": row["mode"],
                "fingerprint": row["fingerprint"],
                "token_estimate": row["token_estimate"],
                "created_at": row["created_at"],
                "document_count": len(json.loads(row["documents_json"])),
                "finding_count": len(json.loads(row["findings_json"])),
                "usage": json.loads(row["usage_json"] or "null"),
            })
            if len(recent) >= limit:
                break
        return recent

    @staticmethod
    def _normalize_sources(sources: list[dict[str, str]] | None) -> list[dict[str, str]]:
        valid_modes = {"repo", "docs", "mail", "mixed", "github", "drive", "gmail"}
        normalized: list[dict[str, str]] = []
        for item in sources or []:
            mode = str(item.get("mode", "")).strip()
            path = str(item.get("path", "")).strip()
            if mode not in valid_modes or not path:
                raise ValueError("Each project source needs a valid mode and path.")
            label = str(item.get("label", "")).strip() or path.rstrip("/").split("/")[-1] or path
            source_id = str(item.get("id", "")).strip() or secrets.token_hex(4)
            normalized.append({"id": source_id, "label": label, "mode": mode, "path": path})
        return normalized

    def _project_dict(self, row: sqlite3.Row) -> dict[str, object]:
        root = f"project://{row['id']}"
        latest = self.latest_for_root(root, "all")
        last_scan = None
        if latest is not None:
            last_scan = {
                "id": latest.id,
                "fingerprint": latest.fingerprint,
                "token_estimate": latest.token_estimate,
                "created_at": latest.created_at,
                "document_count": len(latest.documents),
                "finding_count": len(latest.findings),
                "usage": latest.usage,
            }
        return {
            "id": row["id"],
            "name": row["name"],
            "description": row["description"],
            "sources": json.loads(row["sources_json"]),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "last_scan": last_scan,
        }

    def list_projects(self) -> list[dict[str, object]]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM projects ORDER BY updated_at DESC, id DESC"
            ).fetchall()
        return [self._project_dict(row) for row in rows]

    def get_project(self, project_id: int) -> dict[str, object] | None:
        with self._connect() as connection:
            row = connection.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        return self._project_dict(row) if row else None

    def create_project(self, name: str, description: str = "", sources: list[dict[str, str]] | None = None) -> dict[str, object]:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Project name is required.")
        now = datetime.now(timezone.utc).isoformat()
        normalized = self._normalize_sources(sources)
        with self._connect() as connection:
            cursor = connection.execute(
                """INSERT INTO projects (name, description, sources_json, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?)""",
                (clean_name, description.strip(), json.dumps(normalized), now, now),
            )
            project_id = int(cursor.lastrowid)
        project = self.get_project(project_id)
        assert project is not None
        return project

    def update_project(
        self,
        project_id: int,
        *,
        name: str | None = None,
        description: str | None = None,
        sources: list[dict[str, str]] | None = None,
    ) -> dict[str, object] | None:
        existing = self.get_project(project_id)
        if existing is None:
            return None
        clean_name = existing["name"] if name is None else name.strip()
        if not clean_name:
            raise ValueError("Project name is required.")
        clean_desc = existing["description"] if description is None else description.strip()
        next_sources = existing["sources"] if sources is None else self._normalize_sources(sources)
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as connection:
            connection.execute(
                """UPDATE projects
                   SET name = ?, description = ?, sources_json = ?, updated_at = ?
                   WHERE id = ?""",
                (clean_name, clean_desc, json.dumps(next_sources), now, project_id),
            )
        return self.get_project(project_id)

    def delete_project(self, project_id: int) -> bool:
        with self._connect() as connection:
            cursor = connection.execute("DELETE FROM projects WHERE id = ?", (project_id,))
        return cursor.rowcount > 0

    def save(self, pack: PackResult, findings: tuple[Finding, ...], mode: str = "repo", *, usage: dict | None = None) -> ScanRecord:
        created_at = datetime.now(timezone.utc).isoformat()
        documents = [document.to_dict() for document in pack.documents]
        finding_data = [finding.to_dict() for finding in findings]
        with self._connect() as connection:
            cursor = connection.execute(
                """INSERT INTO scans
                   (root, mode, fingerprint, token_estimate, created_at, documents_json, findings_json, usage_json)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (pack.root, mode, pack.fingerprint, pack.token_estimate, created_at,
                 json.dumps(documents), json.dumps(finding_data), json.dumps(usage)),
            )
            scan_id = int(cursor.lastrowid)
        return ScanRecord(scan_id, pack.root, mode, pack.fingerprint, pack.token_estimate, created_at,
                          tuple(documents), findings, usage)

    @staticmethod
    def _record(row: sqlite3.Row) -> ScanRecord:
        raw_findings = json.loads(row["findings_json"])
        findings = tuple(
            Finding(
                id=item["id"], severity=item["severity"], category=item["category"],
                summary=item["summary"], explanation=item["explanation"],
                paths=tuple(item["paths"]), evidence=tuple(item["evidence"]),
                confidence=item["confidence"],
            ) for item in raw_findings
        )
        return ScanRecord(
            id=row["id"], root=row["root"], mode=row["mode"], fingerprint=row["fingerprint"],
            token_estimate=row["token_estimate"], created_at=row["created_at"],
            documents=tuple(json.loads(row["documents_json"])), findings=findings, usage=json.loads(row["usage_json"] or "null"),
        )


def compare_findings(previous: tuple[Finding, ...] | None, current: tuple[Finding, ...]) -> dict[str, list[dict[str, object]]]:
    """Classify findings by stable id and content between consecutive scans."""
    before = {finding.id: finding for finding in (previous or ())}
    after = {finding.id: finding for finding in current}
    result: dict[str, list[dict[str, object]]] = {"new": [], "unchanged": [], "changed": [], "resolved": []}
    for finding_id, finding in after.items():
        if finding_id not in before:
            status = "new"
        elif finding == before[finding_id]:
            status = "unchanged"
        else:
            status = "changed"
        result[status].append(finding.to_dict())
    for finding_id, finding in before.items():
        if finding_id not in after:
            result["resolved"].append(finding.to_dict())
    return result


def compare_documents(previous: tuple[dict[str, object], ...] | None,
                      current: tuple[dict[str, object], ...]) -> dict[str, list[str]]:
    """Classify source paths by content hash between consecutive packs."""
    before = {str(item["path"]): str(item["sha256"]) for item in (previous or ())}
    after = {str(item["path"]): str(item["sha256"]) for item in current}
    return {
        "added": sorted(path for path in after if path not in before),
        "removed": sorted(path for path in before if path not in after),
        "changed": sorted(path for path in after if path in before and after[path] != before[path]),
        "unchanged": sorted(path for path in after if path in before and after[path] == before[path]),
    }
