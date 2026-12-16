use base64::Engine;
use lopdf::Document as PdfDoc;
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::collections::{HashMap, HashSet};
use std::fs;
use std::io::Read;
use std::path::{Path, PathBuf};
use walkdir::WalkDir;
use zip::ZipArchive;

pub const DEFAULT_IGNORED_DIRS: &[&str] = &[
    ".git",
    ".venv",
    "node_modules",
    "dist",
    "build",
    "target",
    "__pycache__",
    ".cache",
    ".next",
    ".svelte-kit",
    ".turbo",
    ".pytest_cache",
    ".dracon",
    ".eve-chat",
    "coverage",
];

pub const DEFAULT_IGNORED_SUFFIXES: &[&str] = &[
    ".7z", ".a", ".avi", ".bin", ".bmp", ".class", ".db", ".dll", ".dylib", ".exe", ".gif", ".gz",
    ".ico", ".jar", ".jpeg", ".jpg", ".lock", ".mov", ".mp3", ".mp4", ".o", ".pdf", ".png", ".pyc",
    ".so", ".sqlite", ".tar", ".tgz", ".tif", ".tiff", ".wasm", ".wav", ".webp", ".zip",
];

pub const DEFAULT_IGNORED_NAMES: &[&str] =
    &[".env", ".env.local", ".env.production", "credentials.json"];
pub const MAIL_SUFFIXES: &[&str] = &[".eml", ".mbox", ".mailbox"];

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct Document {
    pub path: String,
    pub content: String,
    pub sha256: String,
    pub bytes: usize,
    pub source_type: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct PackResult {
    pub root: String,
    pub documents: Vec<Document>,
    pub ignored: Vec<String>,
    pub token_estimate: usize,
    pub fingerprint: String,
    pub prompt: String,
}

pub fn expand_tilde(raw: &str) -> PathBuf {
    if raw == "~" {
        if let Some(home) = std::env::var_os("HOME") {
            return PathBuf::from(home);
        }
    } else if let Some(rest) = raw.strip_prefix("~/") {
        if let Some(home) = std::env::var_os("HOME") {
            return PathBuf::from(home).join(rest);
        }
    }
    PathBuf::from(raw)
}

fn connections_file_resolved() -> Option<PathBuf> {
    let raw = std::env::var("CORPUS_CONNECTIONS")
        .unwrap_or_else(|_| "~/.local/share/corpus/connections.json".to_string());
    fs::canonicalize(expand_tilde(&raw)).ok()
}

pub fn is_text_file(path: &Path) -> bool {
    let ext = path
        .extension()
        .and_then(|s| s.to_str())
        .map(|s| format!(".{}", s.to_ascii_lowercase()))
        .unwrap_or_default();
    if matches!(
        ext.as_str(),
        ".md"
            | ".rst"
            | ".toml"
            | ".yaml"
            | ".yml"
            | ".json"
            | ".xml"
            | ".ts"
            | ".tsx"
            | ".js"
            | ".jsx"
            | ".py"
            | ".go"
            | ".rs"
            | ".java"
            | ".rb"
            | ".sh"
            | ".sql"
            | ".html"
            | ".css"
            | ".txt"
    ) {
        return true;
    }
    match mime_guess::from_path(path).first() {
        None => true,
        Some(mime) => mime.type_() == "text",
    }
}

pub fn is_ignored_name_or_suffix(path: &Path) -> bool {
    let name = path.file_name().and_then(|s| s.to_str()).unwrap_or("");
    if DEFAULT_IGNORED_NAMES.contains(&name) || name.starts_with(".env") {
        return true;
    }
    let ext = path
        .extension()
        .and_then(|s| s.to_str())
        .map(|s| format!(".{}", s.to_ascii_lowercase()))
        .unwrap_or_default();
    DEFAULT_IGNORED_SUFFIXES.contains(&ext.as_str())
}

pub fn has_ignored_dir_component(path: &Path) -> bool {
    path.components().any(|c| {
        let s = c.as_os_str().to_string_lossy();
        DEFAULT_IGNORED_DIRS.contains(&s.as_ref()) || s.ends_with(".egg-info")
    })
}

fn sha256_hex(bytes: &[u8]) -> String {
    let mut hasher = Sha256::new();
    hasher.update(bytes);
    hex::encode(hasher.finalize())
}

fn extract_pdf(path: &Path) -> Result<String, String> {
    let doc = PdfDoc::load(path).map_err(|e| e.to_string())?;
    let pages: Vec<u32> = doc.get_pages().keys().copied().collect();
    if pages.is_empty() {
        return Err("empty pdf".into());
    }
    let mut out = Vec::new();
    for p in pages {
        if let Ok(text) = doc.extract_text(&[p]) {
            out.push(text);
        }
    }
    Ok(out.join("\n\n"))
}

fn extract_docx(path: &Path) -> Result<String, String> {
    let file = fs::File::open(path).map_err(|e| e.to_string())?;
    let mut archive = ZipArchive::new(file).map_err(|e| e.to_string())?;
    let mut entry = archive
        .by_name("word/document.xml")
        .map_err(|e| e.to_string())?;
    let mut xml = String::new();
    entry.read_to_string(&mut xml).map_err(|e| e.to_string())?;
    let doc = roxmltree::Document::parse(&xml).map_err(|e| e.to_string())?;
    let mut paragraphs = Vec::new();
    for node in doc.descendants() {
        if node.has_tag_name((
            "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
            "p",
        )) || node.tag_name().name() == "p"
        {
            let mut text = String::new();
            for child in node.descendants() {
                if child.tag_name().name() == "t" {
                    if let Some(t) = child.text() {
                        text.push_str(t);
                    }
                }
            }
            if !text.is_empty() {
                paragraphs.push(text);
            }
        }
    }
    Ok(paragraphs.join("\n"))
}

fn extract_pptx(path: &Path) -> Result<String, String> {
    let file = fs::File::open(path).map_err(|e| e.to_string())?;
    let mut archive = ZipArchive::new(file).map_err(|e| e.to_string())?;
    let mut slides: Vec<String> = (0..archive.len())
        .filter_map(|i| archive.by_index(i).ok().map(|f| f.name().to_string()))
        .filter(|name| name.starts_with("ppt/slides/slide") && name.ends_with(".xml"))
        .collect();
    slides.sort();
    let mut texts = Vec::new();
    for name in slides {
        let mut entry = archive.by_name(&name).map_err(|e| e.to_string())?;
        let mut xml = String::new();
        entry.read_to_string(&mut xml).map_err(|e| e.to_string())?;
        let doc = roxmltree::Document::parse(&xml).map_err(|e| e.to_string())?;
        for node in doc.descendants() {
            if node.tag_name().name() == "t" {
                if let Some(t) = node.text() {
                    if !t.is_empty() {
                        texts.push(t.to_string());
                    }
                }
            }
        }
    }
    Ok(texts.join("\n"))
}

fn extract_odt(path: &Path) -> Result<String, String> {
    let file = fs::File::open(path).map_err(|e| e.to_string())?;
    let mut archive = ZipArchive::new(file).map_err(|e| e.to_string())?;
    let mut entry = archive.by_name("content.xml").map_err(|e| e.to_string())?;
    let mut xml = String::new();
    entry.read_to_string(&mut xml).map_err(|e| e.to_string())?;
    let doc = roxmltree::Document::parse(&xml).map_err(|e| e.to_string())?;
    let mut paragraphs = Vec::new();
    for node in doc.descendants() {
        if matches!(node.tag_name().name(), "p" | "h") {
            let mut text = String::new();
            for d in node.descendants() {
                if d.is_text() {
                    if let Some(t) = d.text() {
                        text.push_str(t);
                    }
                }
            }
            if !text.is_empty() {
                paragraphs.push(text);
            }
        }
    }
    Ok(paragraphs.join("\n"))
}

fn extract_rtf(path: &Path) -> Result<String, String> {
    let bytes = fs::read(path).map_err(|e| e.to_string())?;
    let mut raw: String = bytes.iter().map(|&b| b as char).collect();
    raw = raw
        .replace("\\par ", "\n")
        .replace("\\par", "\n")
        .replace("\\line ", "\n");
    let mut out = String::with_capacity(raw.len());
    let chars: Vec<char> = raw.chars().collect();
    let mut i = 0;
    while i < chars.len() {
        let c = chars[i];
        if c == '\\' {
            i += 1;
            if i < chars.len() && chars[i] == '\'' {
                i = (i + 3).min(chars.len());
            } else {
                while i < chars.len() && chars[i].is_ascii_alphabetic() {
                    i += 1;
                }
                if i < chars.len() && chars[i] == '-' {
                    i += 1;
                }
                while i < chars.len() && chars[i].is_ascii_digit() {
                    i += 1;
                }
                if i < chars.len() && chars[i] == ' ' {
                    i += 1;
                }
            }
        } else if c == '{' || c == '}' {
            i += 1;
        } else {
            out.push(c);
            i += 1;
        }
    }
    Ok(out.trim().to_string())
}

fn decode_qp(input: &str) -> String {
    let normalized = input.replace("\r\n", "\n");
    let mut bytes = Vec::with_capacity(normalized.len());
    let raw = normalized.as_bytes();
    let mut i = 0;
    while i < raw.len() {
        if raw[i] == b'=' {
            if i + 1 < raw.len() && raw[i + 1] == b'\n' {
                i += 2;
                continue;
            }
            if i + 2 < raw.len() {
                if let (Some(h), Some(l)) = (
                    (raw[i + 1] as char).to_digit(16),
                    (raw[i + 2] as char).to_digit(16),
                ) {
                    bytes.push(((h << 4) | l) as u8);
                    i += 3;
                    continue;
                }
            }
        }
        bytes.push(raw[i]);
        i += 1;
    }
    String::from_utf8_lossy(&bytes).into_owned()
}

fn parse_rfc822(raw_bytes: &[u8]) -> (HashMap<String, String>, String) {
    let raw = String::from_utf8_lossy(raw_bytes).replace("\r\n", "\n");
    let (head, body) = raw.split_once("\n\n").unwrap_or((&raw, ""));
    let mut headers: HashMap<String, String> = HashMap::new();
    let mut last_key: Option<String> = None;
    for line in head.lines() {
        if (line.starts_with(' ') || line.starts_with('\t')) && last_key.is_some() {
            if let Some(k) = &last_key {
                if let Some(val) = headers.get_mut(k) {
                    val.push(' ');
                    val.push_str(line.trim());
                }
            }
        } else if let Some((k, v)) = line.split_once(':') {
            let key = k.trim().to_ascii_lowercase();
            headers.insert(key.clone(), v.trim().to_string());
            last_key = Some(key);
        }
    }

    let ctype = headers.get("content-type").cloned().unwrap_or_default();
    let text = if let Some(b_idx) = ctype.to_ascii_lowercase().find("boundary=") {
        let rest = &ctype[b_idx + 9..];
        let boundary = rest
            .trim_start()
            .trim_start_matches('"')
            .split(['"', ';', '\n', ' '])
            .next()
            .unwrap_or("");
        if !boundary.is_empty() {
            let marker = format!("--{boundary}");
            let mut plain = None;
            for part in body.split(&marker) {
                let trimmed = part.trim_start_matches(['\r', '\n']);
                if trimmed.is_empty() || trimmed.starts_with("--") {
                    continue;
                }
                let (p_head, p_body) = parse_rfc822(trimmed.as_bytes());
                let p_ct = p_head
                    .get("content-type")
                    .map(|s| s.to_ascii_lowercase())
                    .unwrap_or_default();
                if p_ct.is_empty() || p_ct.contains("text/plain") {
                    plain = Some(p_body);
                    break;
                }
            }
            plain.unwrap_or_else(|| body.to_string())
        } else {
            body.to_string()
        }
    } else {
        let cte = headers
            .get("content-transfer-encoding")
            .map(|s| s.to_ascii_lowercase())
            .unwrap_or_default();
        if cte.contains("base64") {
            let compact: String = body.chars().filter(|c| !c.is_whitespace()).collect();
            base64::engine::general_purpose::STANDARD
                .decode(compact)
                .map(|b| String::from_utf8_lossy(&b).into_owned())
                .unwrap_or_else(|_| body.to_string())
        } else if cte.contains("quoted-printable") {
            decode_qp(body)
        } else {
            body.to_string()
        }
    };

    (headers, text)
}

fn split_mbox(raw: &[u8]) -> Vec<Vec<u8>> {
    let text = String::from_utf8_lossy(raw).replace("\r\n", "\n");
    let mut messages = Vec::new();
    let mut current = String::new();
    for line in text.lines() {
        if line.starts_with("From ") && !current.is_empty() {
            messages.push(current.into_bytes());
            current = String::new();
            continue;
        }
        if line.starts_with("From ") && current.is_empty() {
            continue;
        }
        current.push_str(line);
        current.push('\n');
    }
    if !current.trim().is_empty() {
        messages.push(current.into_bytes());
    }
    messages
}

fn mail_documents(root_path: &Path, mixed: bool) -> (Vec<Document>, Vec<String>) {
    let mut documents = Vec::new();
    let mut ignored = Vec::new();
    let mut seen_messages = HashSet::new();
    let private_conn = connections_file_resolved();

    let mut entries: Vec<PathBuf> = WalkDir::new(root_path)
        .follow_links(false)
        .into_iter()
        .filter_map(|e| e.ok())
        .map(|e| e.into_path())
        .collect();
    entries.sort();

    for path in entries {
        if path.is_dir() {
            continue;
        }
        let rel = match path.strip_prefix(root_path) {
            Ok(r) => r,
            Err(_) => continue,
        };
        let relative = rel.to_string_lossy().replace('\\', "/");
        let ext = path
            .extension()
            .and_then(|s| s.to_str())
            .map(|s| format!(".{}", s.to_ascii_lowercase()))
            .unwrap_or_default();
        if mixed && !MAIL_SUFFIXES.contains(&ext.as_str()) {
            continue;
        }
        let name = path.file_name().and_then(|s| s.to_str()).unwrap_or("");
        if name.starts_with('.') {
            continue;
        }
        let is_symlink = fs::symlink_metadata(&path)
            .map(|m| m.file_type().is_symlink())
            .unwrap_or(true);
        if is_symlink
            || !path.is_file()
            || has_ignored_dir_component(rel)
            || private_conn.as_ref() == Some(&path)
        {
            ignored.push(relative);
            continue;
        }

        let raw = match fs::read(&path) {
            Ok(b) => b,
            Err(_) => {
                ignored.push(relative);
                continue;
            }
        };

        let mut parsed_msgs: Vec<(String, String)> = Vec::new();
        if ext == ".eml" {
            let (headers, body) = parse_rfc822(&raw);
            let msg_id = headers
                .get("message-id")
                .cloned()
                .unwrap_or_else(|| relative.clone());
            let formatted = format!(
                "Subject: {}\nFrom: {}\nDate: {}\n\n{}",
                headers.get("subject").map(String::as_str).unwrap_or(""),
                headers.get("from").map(String::as_str).unwrap_or(""),
                headers.get("date").map(String::as_str).unwrap_or(""),
                body
            );
            parsed_msgs.push((msg_id, formatted));
        } else if MAIL_SUFFIXES.contains(&ext.as_str()) {
            for msg_bytes in split_mbox(&raw) {
                let (headers, body) = parse_rfc822(&msg_bytes);
                let msg_id = headers
                    .get("message-id")
                    .cloned()
                    .unwrap_or_else(|| sha256_hex(&msg_bytes));
                let formatted = format!(
                    "Subject: {}\nFrom: {}\nDate: {}\n\n{}",
                    headers.get("subject").map(String::as_str).unwrap_or(""),
                    headers.get("from").map(String::as_str).unwrap_or(""),
                    headers.get("date").map(String::as_str).unwrap_or(""),
                    body
                );
                parsed_msgs.push((msg_id, formatted));
            }
        } else {
            ignored.push(relative);
            continue;
        }

        for (message_id, content) in parsed_msgs {
            let key = {
                let trimmed = message_id.trim();
                if trimmed.is_empty() {
                    sha256_hex(content.as_bytes())
                } else {
                    trimmed.to_string()
                }
            };
            if !seen_messages.insert(key.clone()) {
                ignored.push(relative.clone());
                continue;
            }
            let normalized: String = content
                .lines()
                .filter(|line| !line.trim_start().starts_with('>'))
                .collect::<Vec<_>>()
                .join("\n");
            if normalized.trim().is_empty() {
                ignored.push(relative.clone());
                continue;
            }
            let digest = sha256_hex(normalized.as_bytes());
            let byte_len = normalized.len();
            documents.push(Document {
                path: format!("{relative}#{key}"),
                content: normalized,
                sha256: digest,
                bytes: byte_len,
                source_type: "mail".to_string(),
            });
        }
    }

    (documents, ignored)
}

pub fn pack_directory(root: &str, mode: &str) -> Result<PackResult, String> {
    if !matches!(mode, "repo" | "mail" | "docs" | "mixed") {
        return Err(format!("Unknown scan mode: {mode}"));
    }
    let requested = expand_tilde(root);
    let meta = fs::symlink_metadata(&requested).map_err(|_| format!("Not a directory: {root}"))?;
    if meta.file_type().is_symlink() {
        return Err(format!("Scan root must not be a symlink: {root}"));
    }
    let root_path = fs::canonicalize(&requested).map_err(|_| format!("Not a directory: {root}"))?;
    if !root_path.is_dir() {
        return Err(format!("Not a directory: {root}"));
    }

    let root_str = root_path.to_string_lossy().into_owned();
    if mode == "mail" {
        let (documents, ignored) = mail_documents(&root_path, false);
        return Ok(build_result(&root_str, documents, ignored, mode));
    }

    let (mut documents, mut ignored) = if mode == "mixed" {
        mail_documents(&root_path, true)
    } else {
        (Vec::new(), Vec::new())
    };

    let private_conn = connections_file_resolved();
    let mut entries: Vec<PathBuf> = WalkDir::new(&root_path)
        .follow_links(false)
        .into_iter()
        .filter_map(|e| e.ok())
        .map(|e| e.into_path())
        .collect();
    entries.sort();

    for path in entries {
        if path.is_dir() {
            continue;
        }
        let rel = match path.strip_prefix(&root_path) {
            Ok(r) => r,
            Err(_) => continue,
        };
        let relative = rel.to_string_lossy().replace('\\', "/");
        let ext = path
            .extension()
            .and_then(|s| s.to_str())
            .map(|s| format!(".{}", s.to_ascii_lowercase()))
            .unwrap_or_default();
        if mode == "mixed" && MAIL_SUFFIXES.contains(&ext.as_str()) {
            continue;
        }
        let is_symlink = fs::symlink_metadata(&path)
            .map(|m| m.file_type().is_symlink())
            .unwrap_or(true);
        if is_symlink
            || !path.is_file()
            || has_ignored_dir_component(rel)
            || private_conn.as_ref() == Some(&path)
        {
            ignored.push(relative);
            continue;
        }

        if matches!(mode, "docs" | "mixed") {
            let extracted = match ext.as_str() {
                ".pdf" => Some(extract_pdf(&path)),
                ".docx" => Some(extract_docx(&path)),
                ".pptx" => Some(extract_pptx(&path)),
                ".odt" => Some(extract_odt(&path)),
                ".rtf" => Some(extract_rtf(&path)),
                _ => None,
            };
            if let Some(res) = extracted {
                match res {
                    Ok(content) if !content.trim().is_empty() => {
                        let digest = sha256_hex(content.as_bytes());
                        let bytes = content.len();
                        documents.push(Document {
                            path: relative,
                            content,
                            sha256: digest,
                            bytes,
                            source_type: "document".to_string(),
                        });
                    }
                    _ => ignored.push(relative),
                }
                continue;
            }
        }

        if is_ignored_name_or_suffix(&path) || !is_text_file(&path) {
            ignored.push(relative);
            continue;
        }

        let content = match fs::read_to_string(&path) {
            Ok(c) => c,
            Err(_) => {
                ignored.push(relative);
                continue;
            }
        };
        let digest = sha256_hex(content.as_bytes());
        let bytes = content.len();
        documents.push(Document {
            path: relative,
            content,
            sha256: digest,
            bytes,
            source_type: if matches!(mode, "docs" | "mixed") {
                "document".to_string()
            } else {
                "file".to_string()
            },
        });
    }

    if mode == "mixed" {
        documents.sort_by(|a, b| a.path.cmp(&b.path));
        ignored.sort();
    }

    Ok(build_result(&root_str, documents, ignored, mode))
}

pub fn combine_packs(root: &str, labeled_packs: &[(String, PackResult)], mode: &str) -> PackResult {
    let mut documents = Vec::new();
    let mut ignored = Vec::new();
    let mut used_prefixes: HashSet<String> = HashSet::new();

    for (raw_label, pack) in labeled_packs {
        let mut clean = String::new();
        let mut last_dash = false;
        for ch in raw_label.trim().chars() {
            if ch.is_ascii_alphanumeric() || matches!(ch, '.' | '_' | '-') {
                clean.push(ch);
                last_dash = false;
            } else if !last_dash {
                clean.push('-');
                last_dash = true;
            }
        }
        let clean = clean.trim_matches('-').to_string();
        let clean = if clean.is_empty() {
            "source".to_string()
        } else {
            clean
        };
        let mut prefix = clean.clone();
        let mut count = 2usize;
        while !used_prefixes.insert(prefix.clone()) {
            prefix = format!("{clean}-{count}");
            count += 1;
        }
        for doc in &pack.documents {
            documents.push(Document {
                path: format!("{prefix}/{}", doc.path),
                content: doc.content.clone(),
                sha256: doc.sha256.clone(),
                bytes: doc.bytes,
                source_type: doc.source_type.clone(),
            });
        }
        for item in &pack.ignored {
            ignored.push(format!("{prefix}/{item}"));
        }
    }
    documents.sort_by(|a, b| a.path.cmp(&b.path));
    ignored.sort();
    build_result(root, documents, ignored, mode)
}

pub fn build_result(
    root_label: &str,
    documents: Vec<Document>,
    ignored: Vec<String>,
    mode: &str,
) -> PackResult {
    let body = documents
        .iter()
        .map(|doc| format!("===== FILE: {} =====\n{}", doc.path, doc.content))
        .collect::<Vec<_>>()
        .join("\n\n");
    let prompt = format!(
        "Analyze the complete {mode} corpus below. Report contradictions, stale information, \
        incomplete changes, risks, and useful cross-file connections. Return findings \
        with exact file paths and evidence.\n\n{body}"
    );
    let fp_input = documents
        .iter()
        .map(|doc| format!("{}\0{}", doc.path, doc.sha256))
        .collect::<Vec<_>>()
        .join("\n");
    let fingerprint = sha256_hex(fp_input.as_bytes());
    let token_estimate = prompt.chars().count().div_ceil(4).max(1);
    PackResult {
        root: root_label.to_string(),
        documents,
        ignored,
        token_estimate,
        fingerprint,
        prompt,
    }
}
