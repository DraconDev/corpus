use crate::packer::expand_tilde;
use serde_json::{json, Map, Value};
use std::fs;
use std::io::Write;
use std::path::PathBuf;
use std::sync::Mutex;
use std::time::{Duration, SystemTime, UNIX_EPOCH};

#[derive(Debug, Clone)]
pub struct Provider {
    pub id: &'static str,
    pub name: &'static str,
    pub authorize_url: &'static str,
    pub token_url: &'static str,
    pub scopes: &'static [&'static str],
    pub client_id_env: &'static str,
    pub client_secret_env: &'static str,
}

pub const PROVIDERS: &[Provider] = &[
    Provider {
        id: "github",
        name: "GitHub",
        authorize_url: "https://github.com/login/oauth/authorize",
        token_url: "https://github.com/login/oauth/access_token",
        scopes: &[],
        client_id_env: "CORPUS_GITHUB_CLIENT_ID",
        client_secret_env: "CORPUS_GITHUB_CLIENT_SECRET",
    },
    Provider {
        id: "google",
        name: "Google Drive + Gmail",
        authorize_url: "https://accounts.google.com/o/oauth2/v2/auth",
        token_url: "https://oauth2.googleapis.com/token",
        scopes: &[
            "https://www.googleapis.com/auth/drive.readonly",
            "https://www.googleapis.com/auth/gmail.readonly",
        ],
        client_id_env: "CORPUS_GOOGLE_CLIENT_ID",
        client_secret_env: "CORPUS_GOOGLE_CLIENT_SECRET",
    },
    Provider {
        id: "slack",
        name: "Slack",
        authorize_url: "https://slack.com/oauth/v2/authorize",
        token_url: "https://slack.com/api/oauth.v2.access",
        scopes: &["team:read"],
        client_id_env: "CORPUS_SLACK_CLIENT_ID",
        client_secret_env: "CORPUS_SLACK_CLIENT_SECRET",
    },
    Provider {
        id: "microsoft",
        name: "Microsoft 365",
        authorize_url: "https://login.microsoftonline.com/common/oauth2/v2.0/authorize",
        token_url: "https://login.microsoftonline.com/common/oauth2/v2.0/token",
        scopes: &["User.Read"],
        client_id_env: "CORPUS_MICROSOFT_CLIENT_ID",
        client_secret_env: "CORPUS_MICROSOFT_CLIENT_SECRET",
    },
    Provider {
        id: "dropbox",
        name: "Dropbox",
        authorize_url: "https://www.dropbox.com/oauth2/authorize",
        token_url: "https://api.dropboxapi.com/oauth2/token",
        scopes: &["account_info.read"],
        client_id_env: "CORPUS_DROPBOX_CLIENT_ID",
        client_secret_env: "CORPUS_DROPBOX_CLIENT_SECRET",
    },
];

pub fn find_provider(id: &str) -> Option<&'static Provider> {
    PROVIDERS.iter().find(|p| p.id == id)
}

pub fn redirect_uri(provider: &str) -> String {
    let port = std::env::var("CORPUS_PORT").unwrap_or_else(|_| "8787".to_string());
    let base = std::env::var("CORPUS_PUBLIC_URL")
        .ok()
        .filter(|s| !s.trim().is_empty())
        .unwrap_or_else(|| format!("http://127.0.0.1:{port}"));
    format!("{}/oauth/{}/callback", base.trim_end_matches('/'), provider)
}

fn now_secs() -> f64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|d| d.as_secs_f64())
        .unwrap_or(0.0)
}

#[derive(Debug)]
pub struct ConnectionStore {
    pub path: PathBuf,
    lock: Mutex<()>,
}

impl ConnectionStore {
    pub fn new(path: Option<PathBuf>) -> Self {
        let resolved = path.unwrap_or_else(|| {
            let raw = std::env::var("CORPUS_CONNECTIONS")
                .unwrap_or_else(|_| "~/.local/share/corpus/connections.json".to_string());
            expand_tilde(&raw)
        });
        Self {
            path: resolved,
            lock: Mutex::new(()),
        }
    }

    fn read_map(&self) -> Result<Map<String, Value>, String> {
        let raw = match fs::read_to_string(&self.path) {
            Ok(s) => s,
            Err(e) if e.kind() == std::io::ErrorKind::NotFound => return Ok(Map::new()),
            Err(_) => {
                return Err(
                    "Cannot read the local connection store. Check its permissions and JSON."
                        .to_string(),
                )
            }
        };
        let parsed: Value = serde_json::from_str(&raw).map_err(|_| {
            "Cannot read the local connection store. Check its permissions and JSON.".to_string()
        })?;
        let obj = parsed
            .as_object()
            .ok_or_else(|| "Invalid local connection store. Check its format.".to_string())?;
        for entry in obj.values() {
            let Some(e) = entry.as_object() else {
                return Err("Invalid local connection store. Check its format.".to_string());
            };
            if !e.get("access_token").is_some_and(|v| v.is_string()) {
                return Err("Invalid local connection store. Check its format.".to_string());
            }
            if let Some(exp) = e.get("expires_at") {
                if !exp.is_number() {
                    return Err("Invalid local connection store. Check its format.".to_string());
                }
            }
        }
        Ok(obj.clone())
    }

    fn write_map(&self, saved: &Map<String, Value>) -> Result<(), String> {
        let parent = self
            .path
            .parent()
            .ok_or_else(|| "Invalid connection store path".to_string())?;
        fs::create_dir_all(parent).map_err(|e| e.to_string())?;
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            let _ = fs::set_permissions(parent, fs::Permissions::from_mode(0o700));
        }

        let tmp_path = parent.join(format!(".connections-{}.tmp", std::process::id()));
        {
            #[cfg(unix)]
            let mut file = {
                use std::os::unix::fs::OpenOptionsExt;
                fs::OpenOptions::new()
                    .write(true)
                    .create(true)
                    .truncate(true)
                    .mode(0o600)
                    .open(&tmp_path)
                    .map_err(|e| e.to_string())?
            };
            #[cfg(not(unix))]
            let mut file = fs::File::create(&tmp_path).map_err(|e| e.to_string())?;

            let data =
                serde_json::to_vec(&Value::Object(saved.clone())).map_err(|e| e.to_string())?;
            file.write_all(&data).map_err(|e| e.to_string())?;
        }
        fs::rename(&tmp_path, &self.path).map_err(|e| e.to_string())?;
        Ok(())
    }

    pub fn statuses(&self) -> Result<Vec<Value>, String> {
        let _guard = self.lock.lock().map_err(|_| "Lock poisoned".to_string())?;
        let saved = self.read_map()?;
        let now = now_secs();
        let mut out = Vec::with_capacity(PROVIDERS.len());
        for p in PROVIDERS {
            let info = saved.get(p.id).and_then(|v| v.as_object());
            let expires_at = info
                .and_then(|m| m.get("expires_at"))
                .and_then(|v| v.as_f64());
            let expired = expires_at.is_some_and(|t| t <= now);
            let has_token = info
                .and_then(|m| m.get("access_token"))
                .and_then(|v| v.as_str())
                .is_some_and(|s| !s.is_empty());
            let configured = std::env::var(p.client_id_env).is_ok_and(|v| !v.is_empty())
                && std::env::var(p.client_secret_env).is_ok_and(|v| !v.is_empty());
            out.push(json!({
                "id": p.id,
                "name": p.name,
                "configured": configured,
                "connected": has_token && !expired,
                "expired": expired,
                "callback": redirect_uri(p.id),
                "client_id_env": p.client_id_env,
                "client_secret_env": p.client_secret_env,
                "connected_at": info.and_then(|m| m.get("connected_at")).cloned().unwrap_or(Value::Null),
            }));
        }
        Ok(out)
    }

    pub fn token(&self, provider: &str) -> Result<String, String> {
        let _guard = self.lock.lock().map_err(|_| "Lock poisoned".to_string())?;
        let saved = self.read_map()?;
        let info = saved.get(provider).and_then(|v| v.as_object());
        let token = info
            .and_then(|m| m.get("access_token"))
            .and_then(|v| v.as_str())
            .filter(|s| !s.is_empty());
        let expired = info
            .and_then(|m| m.get("expires_at"))
            .and_then(|v| v.as_f64())
            .is_some_and(|t| t <= now_secs());
        match token {
            Some(t) if !expired => Ok(t.to_string()),
            _ => Err("Sign in again through Connections.".to_string()),
        }
    }

    pub fn save(&self, provider: &str, token: &Value) -> Result<(), String> {
        let _guard = self.lock.lock().map_err(|_| "Lock poisoned".to_string())?;
        let mut saved = self.read_map()?;
        let access_token = token
            .get("access_token")
            .and_then(|v| v.as_str())
            .ok_or_else(|| "No access token returned.".to_string())?;
        let mut entry = Map::new();
        entry.insert(
            "access_token".to_string(),
            Value::String(access_token.to_string()),
        );
        entry.insert("connected_at".to_string(), json!(now_secs() as i64));
        if let Some(exp) = token.get("expires_in").and_then(|v| v.as_i64()) {
            entry.insert("expires_at".to_string(), json!(now_secs() + exp as f64));
        }
        saved.insert(provider.to_string(), Value::Object(entry));
        self.write_map(&saved)
    }

    pub fn remove(&self, provider: &str) -> Result<(), String> {
        let _guard = self.lock.lock().map_err(|_| "Lock poisoned".to_string())?;
        let mut saved = self.read_map()?;
        saved.remove(provider);
        self.write_map(&saved)
    }
}

pub fn authorize_url(provider: &Provider, state: &str) -> Result<String, String> {
    let client_id = std::env::var(provider.client_id_env)
        .ok()
        .filter(|s| !s.is_empty());
    let client_secret = std::env::var(provider.client_secret_env)
        .ok()
        .filter(|s| !s.is_empty());
    let (Some(client_id), Some(_)) = (client_id, client_secret) else {
        return Err(format!(
            "{} OAuth is not configured. Set {} and {}.",
            provider.name, provider.client_id_env, provider.client_secret_env
        ));
    };
    let cb = redirect_uri(provider.id);
    if provider.id == "slack" && !cb.starts_with("https://") {
        return Err("Slack requires an HTTPS callback. Configure CORPUS_PUBLIC_URL.".to_string());
    }
    let mut url = url::Url::parse(provider.authorize_url).map_err(|e| e.to_string())?;
    {
        let mut qp = url.query_pairs_mut();
        qp.append_pair("client_id", &client_id);
        qp.append_pair("redirect_uri", &cb);
        qp.append_pair("response_type", "code");
        qp.append_pair("state", state);
        if !provider.scopes.is_empty() {
            qp.append_pair("scope", &provider.scopes.join(" "));
        }
        if provider.id == "google" {
            qp.append_pair("prompt", "select_account consent");
        }
        if provider.id == "microsoft" {
            qp.append_pair("response_mode", "query");
        }
    }
    Ok(url.into())
}

pub fn http_client() -> Result<reqwest::Client, String> {
    reqwest::Client::builder()
        .redirect(reqwest::redirect::Policy::none())
        .timeout(Duration::from_secs(12))
        .user_agent("corpus-scanner/0.1")
        .build()
        .map_err(|e| format!("HTTP client build failed: {e}"))
}

pub async fn fetch_limited(
    _client: &reqwest::Client,
    req: reqwest::RequestBuilder,
    limit: usize,
) -> Result<Vec<u8>, String> {
    let resp = req
        .send()
        .await
        .map_err(|_| "Could not reach the provider.".to_string())?;
    let status = resp.status();
    if !status.is_success() {
        return Err(format!(
            "Provider returned HTTP {}. Check access and sign in again.",
            status.as_u16()
        ));
    }
    let bytes = resp
        .bytes()
        .await
        .map_err(|_| "Could not reach the provider.".to_string())?;
    if bytes.len() > limit {
        return Err("Provider response too large. Narrow the selection.".to_string());
    }
    Ok(bytes.to_vec())
}

pub async fn exchange_code(
    client: &reqwest::Client,
    provider: &Provider,
    code: &str,
) -> Result<Value, String> {
    let client_id = std::env::var(provider.client_id_env)
        .ok()
        .filter(|s| !s.is_empty());
    let client_secret = std::env::var(provider.client_secret_env)
        .ok()
        .filter(|s| !s.is_empty());
    let (Some(client_id), Some(client_secret)) = (client_id, client_secret) else {
        return Err(format!(
            "{} OAuth credentials are not configured",
            provider.name
        ));
    };
    let cb = redirect_uri(provider.id);
    let req = client
        .post(provider.token_url)
        .header("Accept", "application/json")
        .form(&[
            ("client_id", client_id.as_str()),
            ("client_secret", client_secret.as_str()),
            ("code", code),
            ("redirect_uri", cb.as_str()),
            ("grant_type", "authorization_code"),
        ]);
    let data = fetch_limited(client, req, 8_000_000).await?;
    let payload: Value =
        serde_json::from_slice(&data).map_err(|_| "Invalid token response.".to_string())?;
    if payload
        .get("access_token")
        .and_then(|v| v.as_str())
        .is_none()
    {
        return Err("No access token returned.".to_string());
    }
    if provider.id == "google" {
        let granted: std::collections::HashSet<&str> = payload
            .get("scope")
            .and_then(|v| v.as_str())
            .unwrap_or("")
            .split_whitespace()
            .collect();
        if provider.scopes.iter().any(|req_s| !granted.contains(req_s)) {
            return Err("Both Drive and Gmail permissions are required.".to_string());
        }
    }
    Ok(payload)
}
