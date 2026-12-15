use crate::analysis::Finding;
use crate::packer::{expand_tilde, PackResult};
use chrono::Utc;
use rand::Rng;
use rusqlite::{params, Connection, OptionalExtension, Row};
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::collections::{HashMap, HashSet};
use std::fs;
use std::path::{Path, PathBuf};

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ScanRecord {
    pub id: i64,
    pub root: String,
    pub mode: String,
    pub fingerprint: String,
    pub token_estimate: usize,
    pub created_at: String,
    pub documents: Vec<Value>,
    pub findings: Vec<Finding>,
    pub usage: Option<Value>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ProjectSource {
    pub id: String,
    pub label: String,
    pub mode: String,
    pub path: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct Project {
    pub id: i64,
    pub name: String,
    pub description: String,
    pub sources: Vec<ProjectSource>,
    pub created_at: String,
    pub updated_at: String,
    pub last_scan: Option<Value>,
}

pub fn default_database_path() -> PathBuf {
    if let Ok(configured) = std::env::var("CORPUS_DB") {
        if !configured.trim().is_empty() {
            return expand_tilde(&configured);
        }
    }
    expand_tilde("~/.local/share/corpus/scans.sqlite3")
}

#[derive(Debug, Clone)]
pub struct ScanStore {
    pub database_path: PathBuf,
}

impl ScanStore {
    pub fn new(database_path: Option<PathBuf>) -> Result<Self, String> {
        let path = database_path.unwrap_or_else(default_database_path);
        if let Some(parent) = path.parent() {
            fs::create_dir_all(parent).map_err(|e| format!("Failed to create DB directory: {e}"))?;
        }
        let store = Self { database_path: path };
        let conn = store.connect()?;
        conn.execute_batch(
            "CREATE TABLE IF NOT EXISTS scans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                root TEXT NOT NULL,
                mode TEXT NOT NULL DEFAULT 'repo',
                fingerprint TEXT NOT NULL,
                token_estimate INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                documents_json TEXT NOT NULL,
                findings_json TEXT NOT NULL
            );",
        )
        .map_err(|e| format!("Failed to init scans table: {e}"))?;

        let mut cols = HashSet::new();
        {
            let mut stmt = conn
                .prepare("PRAGMA table_info(scans)")
                .map_err(|e| e.to_string())?;
            let rows = stmt
                .query_map([], |row| row.get::<_, String>(1))
                .map_err(|e| e.to_string())?;
            for r in rows {
                cols.insert(r.map_err(|e| e.to_string())?);
            }
        }
        if !cols.contains("usage_json") {
            conn.execute("ALTER TABLE scans ADD COLUMN usage_json TEXT", [])
                .map_err(|e| e.to_string())?;
        }
        if !cols.contains("mode") {
            conn.execute("ALTER TABLE scans ADD COLUMN mode TEXT NOT NULL DEFAULT 'repo'", [])
                .map_err(|e| e.to_string())?;
        }

        conn.execute_batch(
            "CREATE TABLE IF NOT EXISTS projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                sources_json TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );",
        )
        .map_err(|e| format!("Failed to init projects table: {e}"))?;

        Ok(store)
    }

    fn connect(&self) -> Result<Connection, String> {
        Connection::open(&self.database_path).map_err(|e| format!("DB open failed: {e}"))
    }

    fn row_to_record(row: &Row<'_>) -> rusqlite::Result<ScanRecord> {
        let docs_json: String = row.get("documents_json")?;
        let findings_json: String = row.get("findings_json")?;
        let usage_json: Option<String> = row.get("usage_json")?;
        let documents: Vec<Value> = serde_json::from_str(&docs_json).unwrap_or_default();
        let findings: Vec<Finding> = serde_json::from_str(&findings_json).unwrap_or_default();
        let usage: Option<Value> = usage_json
            .as_deref()
            .and_then(|s| serde_json::from_str(s).ok())
            .and_then(|v| if v == Value::Null { None } else { Some(v) });
        let tok: i64 = row.get("token_estimate")?;
        Ok(ScanRecord {
            id: row.get("id")?,
            root: row.get("root")?,
            mode: row.get("mode")?,
            fingerprint: row.get("fingerprint")?,
            token_estimate: tok.max(0) as usize,
            created_at: row.get("created_at")?,
            documents,
            findings,
            usage,
        })
    }

    pub fn latest_for_root(&self, root: &str, mode: &str) -> Result<Option<ScanRecord>, String> {
        let conn = self.connect()?;
        let mut stmt = conn
            .prepare("SELECT * FROM scans WHERE root = ?1 AND mode = ?2 ORDER BY id DESC LIMIT 1")
            .map_err(|e| e.to_string())?;
        stmt.query_row(params![root, mode], Self::row_to_record)
            .optional()
            .map_err(|e| e.to_string())
    }

    pub fn report_pair(
        &self,
        root: &str,
        mode: &str,
        scan_id: i64,
    ) -> Result<Option<(ScanRecord, Option<ScanRecord>)>, String> {
        let conn = self.connect()?;
        let mut stmt = conn
            .prepare("SELECT * FROM scans WHERE root = ?1 AND mode = ?2 AND id <= ?3 ORDER BY id DESC LIMIT 2")
            .map_err(|e| e.to_string())?;
        let rows: Vec<ScanRecord> = stmt
            .query_map(params![root, mode, scan_id], Self::row_to_record)
            .map_err(|e| e.to_string())?
            .collect::<Result<Vec<_>, _>>()
            .map_err(|e| e.to_string())?;
        if rows.is_empty() || rows[0].id != scan_id {
            return Ok(None);
        }
        let prev = rows.get(1).cloned();
        Ok(Some((rows[0].clone(), prev)))
    }

    pub fn history_for_root(&self, root: &str, mode: &str) -> Result<Vec<Value>, String> {
        let conn = self.connect()?;
        let mut stmt = conn
            .prepare("SELECT id, mode, fingerprint, token_estimate, created_at FROM scans WHERE root = ?1 AND mode = ?2 ORDER BY id DESC")
            .map_err(|e| e.to_string())?;
        let rows = stmt
            .query_map(params![root, mode], |row| {
                Ok(json!({
                    "id": row.get::<_, i64>(0)?,
                    "mode": row.get::<_, String>(1)?,
                    "fingerprint": row.get::<_, String>(2)?,
                    "token_estimate": row.get::<_, i64>(3)?,
                    "created_at": row.get::<_, String>(4)?,
                }))
            })
            .map_err(|e| e.to_string())?
            .collect::<Result<Vec<_>, _>>()
            .map_err(|e| e.to_string())?;
        Ok(rows)
    }

    pub fn recent_scans(&self, limit: usize) -> Result<Vec<Value>, String> {
        let conn = self.connect()?;
        let fetch_limit = (limit * 5).max(40) as i64;
        let mut stmt = conn
            .prepare(
                "SELECT id, root, mode, fingerprint, token_estimate, created_at, documents_json, findings_json, usage_json \
                 FROM scans ORDER BY id DESC LIMIT ?1",
            )
            .map_err(|e| e.to_string())?;
        let rows = stmt
            .query_map(params![fetch_limit], Self::row_to_record)
            .map_err(|e| e.to_string())?
            .collect::<Result<Vec<_>, _>>()
            .map_err(|e| e.to_string())?;

        let mut seen = HashSet::new();
        let mut recent = Vec::new();
        for rec in rows {
            if !seen.insert((rec.root.clone(), rec.mode.clone())) {
                continue;
            }
            recent.push(json!({
                "id": rec.id,
                "root": rec.root,
                "mode": rec.mode,
                "fingerprint": rec.fingerprint,
                "token_estimate": rec.token_estimate,
                "created_at": rec.created_at,
                "document_count": rec.documents.len(),
                "finding_count": rec.findings.len(),
                "usage": rec.usage,
            }));
            if recent.len() >= limit {
                break;
            }
        }
        Ok(recent)
    }

    pub fn save(
        &self,
        pack: &PackResult,
        findings: &[Finding],
        mode: &str,
        usage: Option<&Value>,
    ) -> Result<ScanRecord, String> {
        let created_at = Utc::now().to_rfc3339();
        let documents: Vec<Value> = pack
            .documents
            .iter()
            .map(|d| serde_json::to_value(d).unwrap_or(Value::Null))
            .collect();
        let docs_json = serde_json::to_string(&documents).map_err(|e| e.to_string())?;
        let findings_json = serde_json::to_string(findings).map_err(|e| e.to_string())?;
        let usage_json = serde_json::to_string(&usage).map_err(|e| e.to_string())?;
        let conn = self.connect()?;
        conn.execute(
            "INSERT INTO scans (root, mode, fingerprint, token_estimate, created_at, documents_json, findings_json, usage_json) \
             VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8)",
            params![
                pack.root,
                mode,
                pack.fingerprint,
                pack.token_estimate as i64,
                created_at,
                docs_json,
                findings_json,
                usage_json
            ],
        )
        .map_err(|e| e.to_string())?;
        let id = conn.last_insert_rowid();
        Ok(ScanRecord {
            id,
            root: pack.root.clone(),
            mode: mode.to_string(),
            fingerprint: pack.fingerprint.clone(),
            token_estimate: pack.token_estimate,
            created_at,
            documents,
            findings: findings.to_vec(),
            usage: usage.cloned().filter(|v| !v.is_null()),
        })
    }

    fn normalize_sources(sources: &[ProjectSource]) -> Result<Vec<ProjectSource>, String> {
        let mut normalized = Vec::with_capacity(sources.len());
        for item in sources {
            let mode = item.mode.trim();
            let path = item.path.trim();
            if !matches!(mode, "repo" | "docs" | "mail" | "mixed" | "github" | "drive" | "gmail") || path.is_empty() {
                return Err("Each project source needs a valid mode and path.".to_string());
            }
            let label = item.label.trim();
            let label = if !label.is_empty() {
                label.to_string()
            } else {
                path.trim_end_matches('/')
                    .rsplit('/')
                    .next()
                    .filter(|s| !s.is_empty())
                    .unwrap_or(path)
                    .to_string()
            };
            let id = item.id.trim();
            let id = if !id.is_empty() {
                id.to_string()
            } else {
                let bytes: [u8; 4] = rand::rng().random();
                hex::encode(bytes)
            };
            normalized.push(ProjectSource {
                id,
                label,
                mode: mode.to_string(),
                path: path.to_string(),
            });
        }
        Ok(normalized)
    }

    fn row_to_project(&self, row: &Row<'_>) -> Result<Project, String> {
        let id: i64 = row.get("id").map_err(|e| e.to_string())?;
        let name: String = row.get("name").map_err(|e| e.to_string())?;
        let description: String = row.get("description").map_err(|e| e.to_string())?;
        let sources_json: String = row.get("sources_json").map_err(|e| e.to_string())?;
        let created_at: String = row.get("created_at").map_err(|e| e.to_string())?;
        let updated_at: String = row.get("updated_at").map_err(|e| e.to_string())?;
        let sources: Vec<ProjectSource> = serde_json::from_str(&sources_json).unwrap_or_default();
        let root = format!("project://{id}");
        let latest = self.latest_for_root(&root, "all")?;
        let last_scan = latest.map(|rec| {
            json!({
                "id": rec.id,
                "fingerprint": rec.fingerprint,
                "token_estimate": rec.token_estimate,
                "created_at": rec.created_at,
                "document_count": rec.documents.len(),
                "finding_count": rec.findings.len(),
                "usage": rec.usage,
            })
        });
        Ok(Project {
            id,
            name,
            description,
            sources,
            created_at,
            updated_at,
            last_scan,
        })
    }

    pub fn list_projects(&self) -> Result<Vec<Project>, String> {
        let conn = self.connect()?;
        let mut stmt = conn
            .prepare("SELECT * FROM projects ORDER BY updated_at DESC, id DESC")
            .map_err(|e| e.to_string())?;
        let rows = stmt
            .query_map([], |row| {
                Ok((
                    row.get::<_, i64>("id")?,
                    row.get::<_, String>("name")?,
                    row.get::<_, String>("description")?,
                    row.get::<_, String>("sources_json")?,
                    row.get::<_, String>("created_at")?,
                    row.get::<_, String>("updated_at")?,
                ))
            })
            .map_err(|e| e.to_string())?
            .collect::<Result<Vec<_>, _>>()
            .map_err(|e| e.to_string())?;
        let mut projects = Vec::with_capacity(rows.len());
        for (id, name, description, sources_json, created_at, updated_at) in rows {
            let sources: Vec<ProjectSource> = serde_json::from_str(&sources_json).unwrap_or_default();
            let latest = self.latest_for_root(&format!("project://{id}"), "all")?;
            let last_scan = latest.map(|rec| {
                json!({
                    "id": rec.id,
                    "fingerprint": rec.fingerprint,
                    "token_estimate": rec.token_estimate,
                    "created_at": rec.created_at,
                    "document_count": rec.documents.len(),
                    "finding_count": rec.findings.len(),
                    "usage": rec.usage,
                })
            });
            projects.push(Project {
                id,
                name,
                description,
                sources,
                created_at,
                updated_at,
                last_scan,
            });
        }
        Ok(projects)
    }

    pub fn get_project(&self, project_id: i64) -> Result<Option<Project>, String> {
        let conn = self.connect()?;
        let mut stmt = conn
            .prepare("SELECT * FROM projects WHERE id = ?1")
            .map_err(|e| e.to_string())?;
        let row = stmt
            .query_row(params![project_id], |r| {
                Ok((
                    r.get::<_, i64>("id")?,
                    r.get::<_, String>("name")?,
                    r.get::<_, String>("description")?,
                    r.get::<_, String>("sources_json")?,
                    r.get::<_, String>("created_at")?,
                    r.get::<_, String>("updated_at")?,
                ))
            })
            .optional()
            .map_err(|e| e.to_string())?;
        match row {
            None => Ok(None),
            Some((id, name, description, sources_json, created_at, updated_at)) => {
                let sources: Vec<ProjectSource> = serde_json::from_str(&sources_json).unwrap_or_default();
                let latest = self.latest_for_root(&format!("project://{id}"), "all")?;
                let last_scan = latest.map(|rec| {
                    json!({
                        "id": rec.id,
                        "fingerprint": rec.fingerprint,
                        "token_estimate": rec.token_estimate,
                        "created_at": rec.created_at,
                        "document_count": rec.documents.len(),
                        "finding_count": rec.findings.len(),
                        "usage": rec.usage,
                    })
                });
                Ok(Some(Project {
                    id,
                    name,
                    description,
                    sources,
                    created_at,
                    updated_at,
                    last_scan,
                }))
            }
        }
    }

    pub fn create_project(
        &self,
        name: &str,
        description: &str,
        sources: &[ProjectSource],
    ) -> Result<Project, String> {
        let clean_name = name.trim();
        if clean_name.is_empty() {
            return Err("Project name is required.".to_string());
        }
        let now = Utc::now().to_rfc3339();
        let normalized = Self::normalize_sources(sources)?;
        let sources_json = serde_json::to_string(&normalized).map_err(|e| e.to_string())?;
        let conn = self.connect()?;
        conn.execute(
            "INSERT INTO projects (name, description, sources_json, created_at, updated_at) VALUES (?1, ?2, ?3, ?4, ?5)",
            params![clean_name, description.trim(), sources_json, now, now],
        )
        .map_err(|e| e.to_string())?;
        let id = conn.last_insert_rowid();
        self.get_project(id)?.ok_or_else(|| "Failed to load created project".to_string())
    }

    pub fn update_project(
        &self,
        project_id: i64,
        name: Option<&str>,
        description: Option<&str>,
        sources: Option<&[ProjectSource]>,
    ) -> Result<Option<Project>, String> {
        let Some(existing) = self.get_project(project_id)? else {
            return Ok(None);
        };
        let clean_name = match name {
            Some(n) => {
                let t = n.trim();
                if t.is_empty() {
                    return Err("Project name is required.".to_string());
                }
                t.to_string()
            }
            None => existing.name,
        };
        let clean_desc = match description {
            Some(d) => d.trim().to_string(),
            None => existing.description,
        };
        let next_sources = match sources {
            Some(s) => Self::normalize_sources(s)?,
            None => existing.sources,
        };
        let sources_json = serde_json::to_string(&next_sources).map_err(|e| e.to_string())?;
        let now = Utc::now().to_rfc3339();
        let conn = self.connect()?;
        conn.execute(
            "UPDATE projects SET name = ?1, description = ?2, sources_json = ?3, updated_at = ?4 WHERE id = ?5",
            params![clean_name, clean_desc, sources_json, now, project_id],
        )
        .map_err(|e| e.to_string())?;
        self.get_project(project_id)
    }

    pub fn delete_project(&self, project_id: i64) -> Result<bool, String> {
        let conn = self.connect()?;
        let affected = conn
            .execute("DELETE FROM projects WHERE id = ?1", params![project_id])
            .map_err(|e| e.to_string())?;
        Ok(affected > 0)
    }
}

pub fn compare_findings(previous: Option<&[Finding]>, current: &[Finding]) -> Value {
    let before: HashMap<&str, &Finding> = previous
        .unwrap_or(&[])
        .iter()
        .map(|f| (f.id.as_str(), f))
        .collect();
    let after: HashMap<&str, &Finding> = current.iter().map(|f| (f.id.as_str(), f)).collect();

    let mut new_list = Vec::new();
    let mut unchanged_list = Vec::new();
    let mut changed_list = Vec::new();
    let mut resolved_list = Vec::new();

    for f in current {
        let val = serde_json::to_value(f).unwrap_or(Value::Null);
        match before.get(f.id.as_str()) {
            None => new_list.push(val),
            Some(prev) if *prev == f => unchanged_list.push(val),
            Some(_) => changed_list.push(val),
        }
    }
    for f in previous.unwrap_or(&[]) {
        if !after.contains_key(f.id.as_str()) {
            resolved_list.push(serde_json::to_value(f).unwrap_or(Value::Null));
        }
    }
    json!({
        "new": new_list,
        "unchanged": unchanged_list,
        "changed": changed_list,
        "resolved": resolved_list,
    })
}

pub fn compare_documents(previous: Option<&[Value]>, current: &[Value]) -> Value {
    let extract = |list: &[Value]| -> HashMap<String, String> {
        list.iter()
            .filter_map(|v| {
                Some((
                    v.get("path")?.as_str()?.to_string(),
                    v.get("sha256")?.as_str()?.to_string(),
                ))
            })
            .collect()
    };
    let before = extract(previous.unwrap_or(&[]));
    let after = extract(current);

    let mut added: Vec<String> = after
        .keys()
        .filter(|p| !before.contains_key(*p))
        .cloned()
        .collect();
    let mut removed: Vec<String> = before
        .keys()
        .filter(|p| !after.contains_key(*p))
        .cloned()
        .collect();
    let mut changed: Vec<String> = after
        .iter()
        .filter(|(p, h)| before.get(*p).is_some_and(|bh| bh != *h))
        .map(|(p, _)| p.clone())
        .collect();
    let mut unchanged: Vec<String> = after
        .iter()
        .filter(|(p, h)| before.get(*p).is_some_and(|bh| bh == *h))
        .map(|(p, _)| p.clone())
        .collect();

    added.sort();
    removed.sort();
    changed.sort();
    unchanged.sort();
    json!({
        "added": added,
        "removed": removed,
        "changed": changed,
        "unchanged": unchanged,
    })
}
