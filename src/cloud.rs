use crate::oauth::fetch_limited;
use crate::packer::{
    has_ignored_dir_component, is_ignored_name_or_suffix, is_text_file, pack_directory, PackResult,
    DEFAULT_IGNORED_NAMES,
};
use base64::Engine;
use rand::Rng;
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::fs;
use std::path::{Path, PathBuf};

pub const GITHUB_CONTEXT_BYTES: usize = 14_000_000;

pub fn provider_for_mode(mode: &str) -> Option<&'static str> {
    match mode {
        "github" => Some("github"),
        "gmail" | "drive" => Some("google"),
        _ => None,
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct RepoSummary {
    pub full_name: String,
    pub private: bool,
    pub default_branch: String,
    pub description: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct DriveFolder {
    pub id: String,
    pub name: String,
}

fn encode_segment(s: &str) -> String {
    url::form_urlencoded::byte_serialize(s.as_bytes())
        .collect::<String>()
        .replace('+', "%20")
}

fn is_valid_github_slug(selection: &str) -> bool {
    let parts: Vec<&str> = selection.split('/').collect();
    if parts.len() != 2 {
        return false;
    }
    let owner = parts[0];
    let repo = parts[1];
    if owner.is_empty() || repo.is_empty() || repo == "." || repo == ".." {
        return false;
    }
    owner
        .chars()
        .all(|c| c.is_ascii_alphanumeric() || c == '_' || c == '-')
        && repo
            .chars()
            .all(|c| c.is_ascii_alphanumeric() || c == '_' || c == '-' || c == '.')
}

fn is_valid_drive_id(selection: &str) -> bool {
    !selection.is_empty()
        && selection
            .chars()
            .all(|c| c.is_ascii_alphanumeric() || c == '_' || c == '-')
}

fn write_snapshot_file(
    root: &Path,
    total: &mut usize,
    name: &str,
    data: &[u8],
) -> Result<(), String> {
    *total += data.len();
    if *total > 32_000_000 {
        return Err("Selection exceeds 32 MB. Choose a smaller source.".to_string());
    }
    if name.contains('\\')
        || name
            .split('/')
            .any(|part| part.is_empty() || part == "." || part == "..")
    {
        return Err("Unsupported provider filename.".to_string());
    }
    let path = root.join(name);
    if let Some(parent) = path.parent() {
        fs::create_dir_all(parent).map_err(|e| e.to_string())?;
    }
    fs::write(path, data).map_err(|e| e.to_string())
}

async fn get_bytes(
    client: &reqwest::Client,
    token: &str,
    url: &str,
    params: &[(&str, &str)],
) -> Result<Vec<u8>, String> {
    let mut parsed = url::Url::parse(url).map_err(|e| e.to_string())?;
    if !params.is_empty() {
        let mut qp = parsed.query_pairs_mut();
        for (k, v) in params {
            qp.append_pair(k, v);
        }
    }
    let req = client
        .get(parsed)
        .bearer_auth(token)
        .header("Accept", "application/vnd.github+json");
    fetch_limited(client, req, 8_000_000).await
}

async fn get_json(
    client: &reqwest::Client,
    token: &str,
    url: &str,
    params: &[(&str, &str)],
) -> Result<Value, String> {
    let data = get_bytes(client, token, url, params).await?;
    serde_json::from_slice(&data).map_err(|e| format!("Invalid provider JSON: {e}"))
}

fn eligible_github_blob(item: &Value) -> bool {
    let item_type = item.get("type").and_then(|v| v.as_str()).unwrap_or("");
    let mode = item.get("mode").and_then(|v| v.as_str()).unwrap_or("");
    let Some(path_str) = item.get("path").and_then(|v| v.as_str()) else {
        return false;
    };
    let path = Path::new(path_str);
    !(item_type != "blob"
        || mode == "120000"
        || has_ignored_dir_component(path)
        || is_ignored_name_or_suffix(path)
        || !is_text_file(path))
}

fn decode_b64_standard(s: &str) -> Result<Vec<u8>, String> {
    let compact: String = s.chars().filter(|c| !c.is_whitespace()).collect();
    base64::engine::general_purpose::STANDARD
        .decode(compact)
        .map_err(|e| format!("Invalid base64 payload: {e}"))
}

fn decode_b64_urlsafe(s: &str) -> Result<Vec<u8>, String> {
    let compact: String = s.chars().filter(|c| !c.is_whitespace()).collect();
    base64::engine::general_purpose::URL_SAFE_NO_PAD
        .decode(compact.trim_end_matches('='))
        .map_err(|e| format!("Invalid base64url payload: {e}"))
}

fn github_api_base() -> String {
    std::env::var("CORPUS_GITHUB_API")
        .ok()
        .filter(|s| !s.trim().is_empty())
        .unwrap_or_else(|| "https://api.github.com".to_string())
}

fn drive_api_base() -> String {
    std::env::var("CORPUS_DRIVE_API")
        .ok()
        .filter(|s| !s.trim().is_empty())
        .unwrap_or_else(|| "https://www.googleapis.com".to_string())
}

fn gmail_api_base() -> String {
    std::env::var("CORPUS_GMAIL_API")
        .ok()
        .filter(|s| !s.trim().is_empty())
        .unwrap_or_else(|| "https://gmail.googleapis.com".to_string())
}

#[allow(clippy::too_many_arguments)]
async fn pack_github_repo(
    client: &reqwest::Client,
    token: &str,
    root: &Path,
    total_written: &mut usize,
    selection: &str,
    prefix: &str,
    max_files: usize,
    budget_bytes: usize,
    used_bytes: &mut usize,
    ignore_truncated: bool,
) -> Result<Vec<String>, String> {
    let api = format!(
        "{}/repos/{selection}",
        github_api_base().trim_end_matches('/')
    );
    let meta = get_json(client, token, &api, &[]).await?;
    let branch = meta
        .get("default_branch")
        .and_then(|v| v.as_str())
        .unwrap_or("main");
    let tree_url = format!("{api}/git/trees/{}", encode_segment(branch));
    let tree = get_json(client, token, &tree_url, &[("recursive", "1")]).await?;
    if tree.get("truncated").and_then(|v| v.as_bool()) == Some(true) {
        if ignore_truncated {
            return Ok(vec![format!("{prefix}(repository tree truncated)")]);
        }
        return Err("Repository tree is too large to preview.".to_string());
    }

    let mut skipped = Vec::new();
    let mut count = 0usize;
    let items = tree
        .get("tree")
        .and_then(|v| v.as_array())
        .cloned()
        .unwrap_or_default();
    for item in items {
        if !eligible_github_blob(&item) {
            continue;
        }
        let path_str = item.get("path").and_then(|v| v.as_str()).unwrap_or("");
        let blob_size = item.get("size").and_then(|v| v.as_u64()).unwrap_or(0) as usize;
        if blob_size > 512_000 {
            skipped.push(format!("{prefix}{path_str} (>512 KB)"));
            continue;
        }
        if count >= max_files || (*used_bytes + blob_size > budget_bytes && *used_bytes > 0) {
            skipped.push(format!("{prefix}{path_str} (context budget)"));
            break;
        }
        let sha = item.get("sha").and_then(|v| v.as_str()).unwrap_or("");
        let blob_url = format!("{api}/git/blobs/{}", encode_segment(sha));
        let payload = get_json(client, token, &blob_url, &[]).await?;
        let content_b64 = payload
            .get("content")
            .and_then(|v| v.as_str())
            .unwrap_or("");
        let raw = decode_b64_standard(content_b64)?;
        if *used_bytes + raw.len() > budget_bytes && *used_bytes > 0 {
            skipped.push(format!("{prefix}{path_str} (context budget)"));
            break;
        }
        write_snapshot_file(root, total_written, &format!("{prefix}{path_str}"), &raw)?;
        *used_bytes += raw.len();
        count += 1;
    }

    Ok(skipped)
}

struct TempDirGuard(PathBuf);
impl Drop for TempDirGuard {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

pub async fn snapshot(
    client: &reqwest::Client,
    mode: &str,
    selection: &str,
    token: &str,
) -> Result<PackResult, String> {
    let rand_id: [u8; 8] = rand::rng().random();
    let temp_dir = std::env::temp_dir().join(format!("corpus-snap-{}", hex::encode(rand_id)));
    fs::create_dir_all(&temp_dir).map_err(|e| e.to_string())?;
    let _guard = TempDirGuard(temp_dir.clone());

    let mut total_written = 0usize;
    let mut extra_ignored = Vec::new();

    let local_mode = match mode {
        "gmail" => {
            let api = format!(
                "{}/gmail/v1/users/me/messages",
                gmail_api_base().trim_end_matches('/')
            );
            let page = get_json(
                client,
                token,
                &api,
                &[("q", selection), ("maxResults", "50")],
            )
            .await?;
            let msgs = page
                .get("messages")
                .and_then(|v| v.as_array())
                .cloned()
                .unwrap_or_default();
            for item in msgs {
                let Some(mid) = item.get("id").and_then(|v| v.as_str()) else {
                    continue;
                };
                let msg_url = format!("{api}/{}", encode_segment(mid));
                let payload = get_json(client, token, &msg_url, &[("format", "raw")]).await?;
                let raw_str = payload.get("raw").and_then(|v| v.as_str()).unwrap_or("");
                let raw_bytes = decode_b64_urlsafe(raw_str)?;
                write_snapshot_file(
                    &temp_dir,
                    &mut total_written,
                    &format!("{mid}.eml"),
                    &raw_bytes,
                )?;
            }
            "mail"
        }
        "drive" => {
            if !is_valid_drive_id(selection) {
                return Err("Enter a Drive folder ID.".to_string());
            }
            let api = format!("{}/drive/v3/files", drive_api_base().trim_end_matches('/'));
            let q = format!("'{selection}' in parents and trashed=false");
            let page = get_json(
                client,
                token,
                &api,
                &[
                    ("q", &q),
                    ("pageSize", "50"),
                    ("fields", "nextPageToken,files(id,name,mimeType)"),
                    ("orderBy", "name"),
                ],
            )
            .await?;
            let files = page
                .get("files")
                .and_then(|v| v.as_array())
                .cloned()
                .unwrap_or_default();
            for item in files {
                let kind = item.get("mimeType").and_then(|v| v.as_str()).unwrap_or("");
                let fid = item.get("id").and_then(|v| v.as_str()).unwrap_or("");
                let fname = item.get("name").and_then(|v| v.as_str()).unwrap_or(fid);
                let url = format!("{api}/{}", encode_segment(fid));
                let safe_name = format!("{fid}-{}", fname.replace('/', "_"));
                if kind == "application/vnd.google-apps.document" {
                    let bytes = get_bytes(
                        client,
                        token,
                        &format!("{url}/export"),
                        &[("mimeType", "text/plain")],
                    )
                    .await?;
                    write_snapshot_file(
                        &temp_dir,
                        &mut total_written,
                        &format!("{safe_name}.txt"),
                        &bytes,
                    )?;
                } else if (kind.starts_with("text/")
                    || matches!(kind, "application/json" | "application/xml"))
                    && !DEFAULT_IGNORED_NAMES.contains(&fname)
                    && !fname.starts_with(".env")
                {
                    let bytes = get_bytes(client, token, &url, &[("alt", "media")]).await?;
                    write_snapshot_file(
                        &temp_dir,
                        &mut total_written,
                        &format!("{safe_name}.txt"),
                        &bytes,
                    )?;
                }
            }
            "docs"
        }
        "github" => {
            if selection == "*" {
                let repos = list_github_repos(client, token, 100).await?;
                if repos.is_empty() {
                    return Err("No accessible GitHub repositories found.".to_string());
                }
                let mut used_bytes = 0usize;
                for repo in repos.into_iter().take(40) {
                    if used_bytes >= GITHUB_CONTEXT_BYTES {
                        extra_ignored.push(format!("{}/ (context budget)", repo.full_name));
                        continue;
                    }
                    let prefix = format!("{}/", repo.full_name);
                    match pack_github_repo(
                        client,
                        token,
                        &temp_dir,
                        &mut total_written,
                        &repo.full_name,
                        &prefix,
                        150,
                        GITHUB_CONTEXT_BYTES,
                        &mut used_bytes,
                        true,
                    )
                    .await
                    {
                        Ok(skipped) => extra_ignored.extend(skipped),
                        Err(e) => extra_ignored.push(format!("{}/ ({e})", repo.full_name)),
                    }
                }
            } else {
                if !is_valid_github_slug(selection) {
                    return Err("Enter owner/repository or * for all repositories.".to_string());
                }
                let mut used_bytes = 0usize;
                extra_ignored = pack_github_repo(
                    client,
                    token,
                    &temp_dir,
                    &mut total_written,
                    selection,
                    "",
                    400,
                    GITHUB_CONTEXT_BYTES,
                    &mut used_bytes,
                    false,
                )
                .await?;
            }
            "repo"
        }
        _ => return Err(format!("Unsupported cloud mode: {mode}")),
    };

    let mut pack = pack_directory(&temp_dir.to_string_lossy(), local_mode)?;
    if !extra_ignored.is_empty() {
        pack.ignored.extend(extra_ignored);
    }
    pack.root = format!("{mode}://{selection}");
    Ok(pack)
}

pub async fn list_github_repos(
    client: &reqwest::Client,
    token: &str,
    per_page: usize,
) -> Result<Vec<RepoSummary>, String> {
    let base = github_api_base();
    let base = base.trim_end_matches('/');
    let url1 = format!("{base}/user/repos?sort=updated&per_page={per_page}");
    let items: Vec<Value> = match get_json(client, token, &url1, &[]).await {
        Ok(Value::Array(arr)) => arr,
        Ok(_) => Vec::new(),
        Err(_) => {
            let url2 = format!("{base}/installation/repositories?per_page={per_page}");
            let v = get_json(client, token, &url2, &[]).await?;
            v.get("repositories")
                .and_then(|r| r.as_array())
                .cloned()
                .unwrap_or_default()
        }
    };

    Ok(items
        .into_iter()
        .filter_map(|repo| {
            let full_name = repo.get("full_name")?.as_str()?.to_string();
            Some(RepoSummary {
                full_name,
                private: repo
                    .get("private")
                    .and_then(|v| v.as_bool())
                    .unwrap_or(false),
                default_branch: repo
                    .get("default_branch")
                    .and_then(|v| v.as_str())
                    .unwrap_or("main")
                    .to_string(),
                description: repo
                    .get("description")
                    .and_then(|v| v.as_str())
                    .unwrap_or("")
                    .to_string(),
            })
        })
        .collect())
}

pub async fn list_drive_folders(
    client: &reqwest::Client,
    token: &str,
) -> Result<Vec<DriveFolder>, String> {
    let api = format!("{}/drive/v3/files", drive_api_base().trim_end_matches('/'));
    let raw = get_json(
        client,
        token,
        &api,
        &[
            (
                "q",
                "mimeType='application/vnd.google-apps.folder' and trashed=false",
            ),
            ("pageSize", "30"),
            ("fields", "files(id,name)"),
            ("orderBy", "modifiedTime desc"),
        ],
    )
    .await?;

    let files = raw
        .get("files")
        .and_then(|v| v.as_array())
        .cloned()
        .unwrap_or_default();
    Ok(files
        .into_iter()
        .filter_map(|item| {
            let id = item.get("id")?.as_str()?.to_string();
            let name = item
                .get("name")
                .and_then(|v| v.as_str())
                .unwrap_or(&id)
                .to_string();
            Some(DriveFolder { id, name })
        })
        .collect())
}
