//! Plans are untrusted suggestions. This module has no storage or file access.
use crate::analysis::json_content;
use crate::oauth::fetch_limited;
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};

const INSTRUCTIONS: &str = r#"Plan a Corpus workspace action. Return only JSON:
{"action":"ask"|"create"|"scan"|"create_scan"|"clarify","name":"","sources":[{"mode":"repo"|"docs"|"mixed"|"mail"|"github"|"drive"|"gmail","path":""}],"focus":"","question":""}
Use ask for questions, explanations, summaries, or comparisons about the selected files. For ask return only {"action":"ask"}. The original user text and selected files will be sent together for an answer. Never use ask to perform an operation, choose another target, answer an unrelated question, or handle ambiguous requests. If a question requires a different project or path, ask the user to select it using clarify.
Use create for a new project, scan for an explicit request to run an audit, create_scan for both. "What does the scan code do?" is ask. "Can you scan this for drift?" is scan. Use name for the requested new or existing project, copied exactly from the request. For the selected target leave name and sources empty. Only include sources explicitly provided verbatim, never guess, expand, or translate a path. GitHub uses owner/repo, Drive uses a folder ID, Gmail a search query. Use mixed for generic local folders. For the selected source use an empty sources array. A scan of multiple sources needs a named project. Put only the requested audit topic in focus. For unclear requests, unsupported actions, deletion, or editing use clarify and a short question suggesting the next step. Never claim an action ran."#;

#[derive(Debug, Deserialize, Serialize, PartialEq)]
#[serde(rename_all = "snake_case")]
pub enum Action {
    Ask,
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
        if self.action == Action::Ask {
            if !self.sources.is_empty()
                || !self.name.is_empty()
                || !self.focus.is_empty()
                || !self.question.is_empty()
            {
                return Err(
                    "Questions use your selected source. Select a target and try again.".into(),
                );
            }
            return Ok(self);
        }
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
    // The demo recognises a small vocabulary without a provider connection.
    let mut plan = Plan {
        action: Action::Clarify,
        name: String::new(),
        sources: Vec::new(),
        focus: String::new(),
        question: "Try a question about the selected files, “Create project Demo” or “Scan the selected source for port conflicts”.".into(),
    };
    let text = prompt.trim_end_matches(['?', '.', '!']).trim();
    let lower = text.to_ascii_lowercase();
    let command = ["please ", "can you ", "could you ", "would you "]
        .iter()
        .find_map(|prefix| lower.strip_prefix(prefix))
        .unwrap_or(&lower);
    let create = [
        "create project ",
        "make project ",
        "create a project ",
        "make a project ",
    ]
    .iter()
    .any(|prefix| command.starts_with(prefix));
    let scan = ["scan ", "audit ", "rescan ", "run a scan", "run an audit"]
        .iter()
        .any(|prefix| command.starts_with(prefix));
    if create || scan {
        plan.action = if !create {
            Action::Scan
        } else if [" and scan", " and audit", " and run a scan"]
            .iter()
            .any(|part| command.contains(part))
        {
            Action::CreateScan
        } else {
            Action::Create
        };
        if !command.contains("selected project") {
            if let Some(start) = lower.find("project ") {
                let start = start + "project ".len();
                let tail = &lower[start..];
                let end = [" and ", " for "]
                    .iter()
                    .filter_map(|part| tail.find(part))
                    .min()
                    .unwrap_or(tail.len());
                plan.name = text[start..start + end].trim().trim_matches('"').to_owned();
            }
        }
        if let Some(start) = lower.find(" for ") {
            plan.focus = text[start + 5..].trim().to_owned();
        }
    } else if [
        "what ",
        "where ",
        "why ",
        "how ",
        "which ",
        "when ",
        "who ",
        "does ",
        "do these ",
        "do the ",
        "is ",
        "are ",
        "summarize ",
        "summarise ",
        "explain ",
        "compare ",
        "list ",
        "show ",
        "find ",
    ]
    .iter()
    .any(|prefix| command.starts_with(prefix))
    {
        plan.action = Action::Ask;
    } else {
        return plan;
    }
    plan.question.clear();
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
    fn distinguishes_questions_from_actions() {
        for prompt in [
            "What port is configured?",
            "Explain the scan code",
            "Summarize these files",
        ] {
            assert_eq!(fixture(prompt).action, Action::Ask);
        }
        assert_eq!(fixture("Can you scan this for drift?").action, Action::Scan);
        assert_eq!(
            fixture("Create a project Alpha and scan it").action,
            Action::CreateScan
        );
        assert_eq!(fixture("Delete this project").action, Action::Clarify);
        assert_eq!(fixture("Do it").action, Action::Clarify);
        for raw in [
            r#"{"action":"ask","sources":[{"mode":"docs","path":"demo"}]}"#,
            r#"{"action":"ask","name":"Other"}"#,
            r#"{"action":"ask","question":"Rewrite"}"#,
        ] {
            assert!(serde_json::from_str::<Plan>(raw)
                .unwrap()
                .validate("What about demo and Other?")
                .is_err());
        }
    }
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
