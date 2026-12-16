//! Plans are untrusted suggestions. This module has no storage or file access.
use crate::analysis::json_content;
use crate::oauth::fetch_limited;
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};

const INSTRUCTIONS: &str = r#"Plan a Corpus workspace action. Return only JSON:
{"action":"create"|"scan"|"create_scan"|"clarify","name":"","sources":[{"mode":"repo"|"docs"|"mixed"|"mail"|"github"|"drive"|"gmail","path":""}],"focus":"","question":""}
Use create for a new project, scan for an audit, create_scan for both. Use name for the requested new or existing project, copied exactly from the request. For the selected target leave name and sources empty. Only include sources explicitly provided verbatim, never guess, expand, or translate a path. GitHub uses owner/repo, Drive uses a folder ID, Gmail a search query. Use mixed for generic local folders. For the selected source use an empty sources array. A scan of multiple sources needs a named project. Put only the requested audit topic in focus. For unclear requests, unsupported actions, deletion, editing, or ordinary questions use clarify and a short question suggesting the next step. Never claim an action ran."#;

#[derive(Debug, Deserialize, Serialize, PartialEq)]
#[serde(rename_all = "snake_case")]
pub enum Action {
    Create,
    Scan,
    CreateScan,
    Clarify,
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Source {
    mode: String,
    path: String,
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Plan {
    action: Action,
    #[serde(default)]
    name: String,
    #[serde(default)]
    sources: Vec<Source>,
    #[serde(default)]
    focus: String,
    #[serde(default)]
    question: String,
}

impl Plan {
    fn validate(mut self, prompt: &str) -> Result<Self, String> {
        self.name = self.name.trim().to_owned();
        self.focus = self.focus.trim().to_owned();
        if self.action == Action::Clarify {
            if self.question.trim().is_empty() || self.question.len() > 600 {
                return Err("Please specify a project or scan.".into());
            }
            return Ok(self);
        }
        if self.name.len() > 120
            || self.name.chars().any(char::is_control)
            || !prompt.to_lowercase().contains(&self.name.to_lowercase())
            || (self.action != Action::Scan && self.name.is_empty())
        {
            return Err("Please include the exact project name in the request.".into());
        }
        if self.action == Action::Scan
            && (self.sources.len() > 1 || (!self.name.is_empty() && !self.sources.is_empty()))
        {
            return Err("Choose one existing project or one source, or create a named project for multiple sources.".into());
        }
        if self.focus.chars().count() > 500 || self.sources.len() > 12 {
            return Err("Use up to 12 sources and a focus of up to 500 characters.".into());
        }
        for source in &self.sources {
            if !matches!(
                source.mode.as_str(),
                "docs" | "repo" | "mixed" | "mail" | "github" | "drive" | "gmail"
            ) || source.path.trim().is_empty()
                || source.path.chars().any(char::is_control)
                || !prompt.contains(&source.path)
                || source.path == "*"
            {
                return Err("Specify exact source paths or choose a target from the menu.".into());
            }
        }
        Ok(self)
    }
}

fn fixture(prompt: &str) -> Plan {
    let lower = prompt.to_lowercase();
    let create = lower.starts_with("create ") || lower.starts_with("make ");
    let scan = lower
        .split_whitespace()
        .any(|s| matches!(s, "scan" | "audit" | "rescan"));
    let mut plan=Plan{action:Action::Clarify,name:String::new(),sources:vec![],focus:String::new(),question:"In demo mode, try ‘Create project Demo and scan it’ or ‘Scan the selected source for port conflicts’.".into()};
    if create
        || lower.starts_with("scan ")
        || lower.starts_with("audit ")
        || lower.starts_with("rescan ")
    {
        plan.action = match (create, scan) {
            (true, true) => Action::CreateScan,
            (true, false) => Action::Create,
            _ => Action::Scan,
        };
        if let Some((_, tail)) = prompt.split_once("project ") {
            plan.name = tail
                .split(" and ")
                .next()
                .unwrap_or_default()
                .split(" for ")
                .next()
                .unwrap_or_default()
                .trim_matches('"')
                .to_owned();
        }
        if let Some((_, focus)) = prompt.split_once(" for ") {
            plan.focus = focus.to_owned();
        }
        plan.question.clear();
    }
    plan
}

pub async fn propose(client: &reqwest::Client, prompt: &str) -> Result<Plan, String> {
    if std::env::var("CORPUS_ANALYZER").as_deref() == Ok("fixture") {
        return fixture(prompt).validate(prompt);
    }
    let key = std::env::var("SUBQ_API_KEY")
        .ok()
        .filter(|s| !s.trim().is_empty())
        .ok_or("Set SUBQ_API_KEY and restart Corpus to use the planner.")?;
    let url = std::env::var("SUBQ_API_URL")
        .unwrap_or_else(|_| "https://api.subq.ai/v1/chat/completions".into());
    let body = json!({
        "model":std::env::var("SUBQ_MODEL").unwrap_or_else(|_|"subq-savant-1.4".into()),
        "messages":[{"role":"system","content":INSTRUCTIONS},{"role":"user","content":prompt}],
        "max_tokens":1200
    });
    let req = client
        .post(url)
        .bearer_auth(key)
        .json(&body)
        .timeout(std::time::Duration::from_secs(60));
    let bytes = fetch_limited(client, req, 128_000).await?;
    let response: Value =
        serde_json::from_slice(&bytes).map_err(|_| "Invalid planner response.")?;
    let raw = json_content(&response)?.trim();
    let plan: Plan = serde_json::from_str(
        raw.trim_start_matches("```json").trim_matches('`').trim(),
    )
    .map_err(|_| "Could not interpret the plan. Try naming a specific project and action.")?;
    plan.validate(prompt)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn validates_actions_and_explicit_sources() {
        assert!(serde_json::from_str::<Plan>(r#"{"action":"delete"}"#).is_err());
        assert!(serde_json::from_str::<Plan>(r#"{"action":"scan","command":"other"}"#).is_err());
        let raw = r#"{"action":"create_scan","name":"Alpha","sources":[{"mode":"docs","path":"demo"},{"mode":"repo","path":"src"}]}"#;
        let plan = || serde_json::from_str::<Plan>(raw).unwrap();
        assert!(plan()
            .validate("Create project Alpha from demo and src and scan it")
            .is_ok());
        assert!(plan().validate("Create project Alpha from demo").is_err());
        assert_eq!(fixture("Create project Demo and scan it").name, "Demo");
        assert_eq!(fixture("Scan project Alpha for drift").focus, "drift");
    }
}
