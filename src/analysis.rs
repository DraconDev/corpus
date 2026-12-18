use crate::packer::PackResult;
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::collections::HashSet;
use std::time::Duration;

const DEFAULT_CONTEXT_LIMIT: usize = 4_000_000;
const AUDIT_OUTPUT_BUDGET: usize = 16_000;
const ASK_OUTPUT_BUDGET: usize = 8_000;

fn context_limit() -> usize {
    std::env::var("CORPUS_CONTEXT_LIMIT")
        .ok()
        .and_then(|value| value.parse().ok())
        .filter(|value| *value > 0)
        .unwrap_or(DEFAULT_CONTEXT_LIMIT)
}

fn char_token_estimate(value: &str) -> usize {
    value.chars().count().div_ceil(4).max(1)
}

pub const FOCUS: &str = "\nReview only the four settlements listed in 00-review.md. For each, join the named\naccount through its routing entry to the dated delivery ledger and compare the exact\nsample's elapsed seconds with its signed deadline including grace. Do not infer an\nindividual value from aggregates. Return one high severity finding per proven missed\ndeadline, using the account name as id. Include the actual and permitted seconds\nin the summary. Cite the contract, routing file and ledger by exact path and quote\ntheir relevant lines. If evidence is missing, omit that finding. No other findings.\n";

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct Finding {
    pub id: String,
    pub severity: String,
    pub category: String,
    pub summary: String,
    pub explanation: String,
    pub paths: Vec<String>,
    pub evidence: Vec<String>,
    pub confidence: String,
}

pub(crate) fn json_content(response: &Value) -> Result<&str, String> {
    let choice = response
        .get("choices")
        .and_then(|c| c.as_array())
        .and_then(|arr| arr.first());
    if let Some(content) = choice
        .and_then(|first| first.get("message"))
        .and_then(|msg| msg.get("content"))
        .and_then(|content| content.as_str())
    {
        return Ok(content);
    }
    // A long input can consume the whole output budget on reasoning, leaving
    // `content` null. Report the provider's own reason instead of a blank
    // failure, so a huge corpus does not look like a broken request.
    let finish = choice
        .and_then(|first| first.get("finish_reason"))
        .and_then(|v| v.as_str())
        .unwrap_or("unknown");
    let completion_tokens = response
        .get("usage")
        .and_then(|u| u.get("completion_tokens"))
        .and_then(Value::as_u64)
        .map(|n| n.to_string())
        .unwrap_or_else(|| "?".to_string());
    let hint = if finish == "length" {
        "The model used its whole output budget before writing an answer."
    } else {
        "The provider returned an empty message."
    };
    Err(format!(
        "Savant returned no text (finish_reason={finish}, completion_tokens={completion_tokens}). {hint} Retry, or scan a smaller selection."
    ))
}

pub fn parse_findings(
    content: &str,
    allowed_paths: Option<&HashSet<String>>,
) -> Result<Vec<Finding>, String> {
    let mut cleaned = content.trim().to_string();
    if cleaned.starts_with("```") {
        if let Some((_, rest)) = cleaned.split_once('\n') {
            cleaned = rest
                .rsplit_once("```")
                .map(|(a, _)| a)
                .unwrap_or(rest)
                .trim()
                .to_string();
        }
    }
    let payload: Value =
        serde_json::from_str(&cleaned).map_err(|e| format!("Invalid JSON findings: {e}"))?;
    let raw_findings = payload
        .get("findings")
        .and_then(|v| v.as_array())
        .ok_or_else(|| "Analysis response must contain a findings array".to_string())?;

    let mut findings = Vec::with_capacity(raw_findings.len());
    let mut ids = HashSet::new();
    let mut rejected = 0usize;
    for (idx, item) in raw_findings.iter().enumerate() {
        let index = idx + 1;
        let obj = item
            .as_object()
            .ok_or_else(|| format!("Finding {index} is not an object"))?;
        for req in [
            "severity",
            "category",
            "summary",
            "explanation",
            "paths",
            "evidence",
            "confidence",
        ] {
            if !obj.contains_key(req) {
                return Err(format!("Finding {index} is missing required fields"));
            }
        }
        let paths_val = obj["paths"]
            .as_array()
            .ok_or_else(|| format!("Finding {index} has invalid paths"))?;
        let mut paths = Vec::with_capacity(paths_val.len());
        for p in paths_val {
            let s = p
                .as_str()
                .ok_or_else(|| format!("Finding {index} has invalid paths"))?;
            let s = s.trim();
            if s.is_empty() {
                return Err(format!("Finding {index} has blank path"));
            }
            paths.push(s.to_string());
        }
        if paths.is_empty() {
            return Err(format!("Finding {index} must cite at least one path"));
        }
        if let Some(allowed) = allowed_paths {
            // A multi-million-token pack often makes the model cite a bare
            // filename where the pack uses a labelled path. Resolve
            // unambiguous basenames, and withhold only the finding whose
            // sources cannot be verified instead of discarding the report.
            let mut resolved = Vec::with_capacity(paths.len());
            let mut verified = true;
            for path in &paths {
                match resolve_path(path, allowed) {
                    Some(found) => resolved.push(found),
                    None => {
                        verified = false;
                        break;
                    }
                }
            }
            if !verified {
                rejected += 1;
                continue;
            }
            paths = resolved;
        }
        let ev_val = obj["evidence"]
            .as_array()
            .ok_or_else(|| format!("Finding {index} has invalid evidence"))?;
        let mut evidence = Vec::with_capacity(ev_val.len());
        for e in ev_val {
            let s = e
                .as_str()
                .ok_or_else(|| format!("Finding {index} has invalid evidence"))?;
            let s = s.trim();
            if s.is_empty() {
                return Err(format!("Finding {index} has blank evidence"));
            }
            evidence.push(s.to_string());
        }
        if evidence.is_empty() {
            return Err(format!("Finding {index} must include evidence"));
        }

        let str_field = |k: &str| -> Result<String, String> {
            obj.get(k)
                .and_then(Value::as_str)
                .map(str::trim)
                .filter(|value| !value.is_empty())
                .map(str::to_string)
                .ok_or_else(|| format!("Finding {index} has invalid or blank {k}"))
        };
        let severity = str_field("severity")?;
        if !matches!(severity.as_str(), "low" | "medium" | "high" | "critical") {
            return Err(format!("Finding {index} has invalid severity"));
        }
        let confidence = str_field("confidence")?;
        if !matches!(confidence.as_str(), "low" | "medium" | "high") {
            return Err(format!("Finding {index} has invalid confidence"));
        }
        let id = obj
            .get("id")
            .map(|v| match v {
                Value::String(s) => s.clone(),
                other => other.to_string(),
            })
            .unwrap_or_else(|| format!("finding-{index}"));
        if id.trim().is_empty() || !ids.insert(id.clone()) {
            return Err(format!("Finding {index} has a duplicate or blank id"));
        }

        findings.push(Finding {
            id,
            severity,
            category: str_field("category")?,
            summary: str_field("summary")?,
            explanation: str_field("explanation")?,
            paths,
            evidence,
            confidence,
        });
    }
    if rejected > 0 {
        if let Some(first) = findings.first_mut() {
            first.explanation = format!(
                "{} ({} finding(s) withheld: the cited source could not be verified.)",
                first.explanation, rejected
            );
        }
    }
    Ok(findings)
}

/// Resolve one citation against the packed document paths: exact match first,
/// then a leading `./`, then an unambiguous basename.
fn resolve_path(cited: &str, allowed: &HashSet<String>) -> Option<String> {
    if allowed.contains(cited) {
        return Some(cited.to_string());
    }
    let wanted = cited.trim_start_matches("./");
    if allowed.contains(wanted) {
        return Some(wanted.to_string());
    }
    let base = wanted.rsplit('/').next().unwrap_or(wanted);
    let mut matches = allowed
        .iter()
        .filter(|candidate| candidate.rsplit('/').next() == Some(base));
    match (matches.next(), matches.next()) {
        (Some(only), None) => Some(only.clone()),
        _ => None,
    }
}

pub fn fixture_findings(pack: &PackResult) -> Vec<Finding> {
    if pack.documents.is_empty() {
        return Vec::new();
    }
    let mut findings = Vec::new();
    // Each offline finding quotes text that exists in the packed corpus, so the
    // demo shows real cross-document contradictions rather than invented ones.
    let drifts: [(&str, &str, &str, &str, &str); 3] = [
        (
            "fixture-atlas-retention",
            "The account team quoted a 60-day retention window against a 30-day policy",
            "quoted a 60-day retention window",
            "retention",
            "Standard event retention is 30 days.",
        ),
        (
            "fixture-atlas-failover",
            "A failover runbook names eu-west-1 as a write promotion target while the baseline keeps it read-only",
            "eu-west-1 as a write promotion target",
            "regional-failover",
            "eu-west-1 read replica",
        ),
        (
            "fixture-atlas-rate-limit",
            "An SDK example allows 12,000 events per request while the platform limit is 10,000",
            "12,000 events per request",
            "rate-limits",
            "10,000 events per request",
        ),
    ];
    for (id, summary, drift, topic, baseline) in drifts {
        let Some(stated) = pack.documents.iter().find(|d| d.content.contains(drift)) else {
            continue;
        };
        let Some(rule) = pack
            .documents
            .iter()
            .find(|d| d.path.contains(topic) && d.content.contains(baseline))
            .or_else(|| pack.documents.iter().find(|d| d.content.contains(baseline)))
        else {
            continue;
        };
        findings.push(Finding {
            id: id.to_string(),
            severity: "high".to_string(),
            category: "contradiction".to_string(),
            summary: summary.to_string(),
            explanation: format!(
                "Offline demo finding read from the packed corpus. {} states the exception; {} states the baseline. Confirm which one is authoritative before relying on either.",
                stated.path, rule.path
            ),
            paths: vec![stated.path.clone(), rule.path.clone()],
            evidence: vec![
                format!("{}: {drift}", stated.path),
                format!("{}: {baseline}", rule.path),
            ],
            confidence: "high".to_string(),
        });
    }
    if !findings.is_empty() {
        return findings;
    }
    let port_docs: Vec<_> = pack
        .documents
        .iter()
        .filter(|d| d.content.contains("8080") || d.content.contains("8081"))
        .collect();
    let has_8080 = port_docs.iter().any(|d| d.content.contains("8080"));
    let has_8081 = port_docs.iter().any(|d| d.content.contains("8081"));
    if has_8080 && has_8081 {
        let paths: Vec<String> = port_docs.iter().map(|d| d.path.clone()).collect();
        let evidence: Vec<String> = port_docs
            .iter()
            .filter_map(|d| {
                d.content
                    .lines()
                    .find(|l| l.contains("8080") || l.contains("8081"))
                    .map(|l| format!("{}: {}", d.path, l.trim()))
            })
            .collect();
        return vec![Finding {
            id: "fixture-port-drift".to_string(),
            severity: "high".to_string(),
            category: "contradiction".to_string(),
            summary: "Service port is inconsistent across the corpus".to_string(),
            explanation: "The demo corpus contains both port 8080 and port 8081. A deployment using one value can disagree with its documentation or configuration.".to_string(),
            paths,
            evidence,
            confidence: "high".to_string(),
        }];
    }
    let doc = &pack.documents[0];
    let first_line: String = doc
        .content
        .lines()
        .next()
        .map(|l| l.chars().take(160).collect())
        .unwrap_or_else(|| "(empty file)".to_string());
    vec![Finding {
        id: "fixture-smoke-1".to_string(),
        severity: "low".to_string(),
        category: "demo".to_string(),
        summary: "Fixture analysis completed".to_string(),
        explanation: "This finding proves the full local scan and report path without making a network request.".to_string(),
        paths: vec![doc.path.clone()],
        evidence: vec![format!("{}: {}", doc.path, first_line)],
        confidence: "high".to_string(),
    }]
}

pub async fn analyze_with_savant(
    pack: &PackResult,
    usage: &mut serde_json::Map<String, Value>,
    focus: &str,
) -> Result<Vec<Finding>, String> {
    if std::env::var("CORPUS_ANALYZER").ok().as_deref() == Some("fixture") {
        return Ok(fixture_findings(pack));
    }
    let api_key = std::env::var("SUBQ_API_KEY")
        .ok()
        .filter(|s| !s.trim().is_empty())
        .ok_or_else(|| "SUBQ_API_KEY is not configured".to_string())?;
    let endpoint = std::env::var("SUBQ_API_URL")
        .unwrap_or_else(|_| "https://api.subq.ai/v1/chat/completions".to_string());
    let model = std::env::var("SUBQ_MODEL").unwrap_or_else(|_| "subq-savant-1.4".to_string());
    let instruction = "Return JSON only in this shape: {\"findings\":[{\"id\":\"...\",\"severity\":\"low|medium|high|critical\",\"category\":\"...\",\"summary\":\"...\",\"explanation\":\"...\",\"paths\":[\"...\"],\"evidence\":[\"short exact excerpts or line references\"],\"confidence\":\"low|medium|high\"}]}";
    let topic = usage
        .get("audit_focus")
        .and_then(Value::as_str)
        .map(|text| format!("Audit focus requested by the user: {text}\n\n"))
        .unwrap_or_default();
    let estimated_prompt_tokens = char_token_estimate(&pack.prompt)
        + char_token_estimate(&topic)
        + char_token_estimate(instruction)
        + char_token_estimate(focus);
    if estimated_prompt_tokens + AUDIT_OUTPUT_BUDGET > context_limit() {
        return Err(format!(
            "Corpus is estimated at {estimated_prompt_tokens} prompt tokens plus {AUDIT_OUTPUT_BUDGET} output tokens, exceeding the configured context limit of {}.",
            context_limit()
        ));
    }
    usage.insert(
        "estimated_prompt_tokens".to_string(),
        json!(estimated_prompt_tokens),
    );

    let body = json!({
        "model": model,
        "messages": [
            {"role": "system", "content": format!("{instruction}{focus}")},
            {"role": "user", "content": format!("{topic}{}",pack.prompt)}
        ],
        "max_tokens": AUDIT_OUTPUT_BUDGET,
        // Measured: at multi-million-token inputs the default reasoning budget
        // is spent before any answer is written, which returns a null message.
        // Low effort produced correct, well-formed findings at 4M tokens in
        // CONTEXT_LIMIT_REPORT.md, so audits ask for it explicitly.
        "reasoning_effort": "low"
    });

    let client = reqwest::Client::builder()
        .timeout(Duration::from_secs(900))
        .build()
        .map_err(|e| format!("Failed to build HTTP client: {e}"))?;

    let resp = client
        .post(&endpoint)
        .bearer_auth(&api_key)
        .json(&body)
        .send()
        .await
        .map_err(|e| format!("Savant request failed: {e}"))?;

    let status = resp.status();
    if !status.is_success() {
        let detail = resp.text().await.unwrap_or_default();
        return Err(format!(
            "Savant request failed with HTTP {}: {}",
            status.as_u16(),
            detail
        ));
    }

    let payload: Value = resp
        .json()
        .await
        .map_err(|e| format!("Invalid Savant JSON response: {e}"))?;

    let used_model = payload
        .get("model")
        .and_then(|v| v.as_str())
        .unwrap_or(&model)
        .to_string();
    let prompt_tokens = payload
        .get("usage")
        .and_then(|u| u.get("prompt_tokens"))
        .cloned()
        .unwrap_or(Value::Null);
    usage.insert("model".to_string(), Value::String(used_model));
    usage.insert("prompt_tokens".to_string(), prompt_tokens);

    let allowed: HashSet<String> = pack.documents.iter().map(|d| d.path.clone()).collect();
    let content = json_content(&payload)?;
    parse_findings(content, Some(&allowed))
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct AskMessage {
    pub role: String,
    pub content: String,
}

pub fn parse_ask_answer(
    content: &str,
    allowed_paths: Option<&HashSet<String>>,
) -> Result<(String, Vec<String>, Vec<String>), String> {
    let mut cleaned = content.trim().to_string();
    if cleaned.starts_with("```") {
        if let Some((_, rest)) = cleaned.split_once('\n') {
            cleaned = rest
                .rsplit_once("```")
                .map(|(a, _)| a)
                .unwrap_or(rest)
                .trim()
                .to_string();
        }
    }
    if let Ok(payload) = serde_json::from_str::<Value>(&cleaned) {
        if let Some(obj) = payload.as_object() {
            if let Some(answer) = obj.get("answer").and_then(|v| v.as_str()) {
                let mut paths = Vec::new();
                if let Some(arr) = obj.get("paths").and_then(|v| v.as_array()) {
                    for p in arr {
                        if let Some(s) = p.as_str() {
                            if allowed_paths.is_none_or(|a| a.contains(s))
                                && !paths.iter().any(|x| x == s)
                            {
                                paths.push(s.to_string());
                            }
                        }
                    }
                }
                let mut citations = Vec::new();
                if let Some(arr) = obj.get("citations").and_then(|v| v.as_array()) {
                    for c in arr {
                        if let Some(s) = c.as_str() {
                            citations.push(s.to_string());
                        }
                    }
                }
                return Ok((answer.to_string(), paths, citations));
            }
        }
    }
    let mut paths = Vec::new();
    if let Some(allowed) = allowed_paths {
        for p in allowed {
            if cleaned.contains(p.as_str()) {
                paths.push(p.clone());
            }
        }
        paths.sort();
        paths.truncate(12);
    }
    Ok((cleaned, paths, Vec::new()))
}

pub fn fixture_ask_answer(pack: &PackResult, question: &str) -> (String, Vec<String>, Vec<String>) {
    if pack.documents.is_empty() {
        return (
            "No documents are loaded in this corpus.".to_string(),
            Vec::new(),
            Vec::new(),
        );
    }
    let terms: Vec<String> = question
        .to_lowercase()
        .split(|c: char| !c.is_alphanumeric() && c != '_' && c != '-')
        .filter(|w| {
            w.len() >= 3
                && !matches!(
                    *w,
                    "what"
                        | "where"
                        | "when"
                        | "which"
                        | "with"
                        | "this"
                        | "that"
                        | "from"
                        | "have"
                        | "does"
                        | "about"
                        | "across"
                        | "these"
                        | "those"
                )
        })
        .map(str::to_string)
        .collect();

    let mut scored: Vec<(usize, &crate::packer::Document, Option<String>)> = pack
        .documents
        .iter()
        .map(|doc| {
            let path_l = doc.path.to_lowercase();
            let content_l = doc.content.to_lowercase();
            let mut score = 0usize;
            for t in &terms {
                if path_l.contains(t) {
                    score += 3;
                }
                if content_l.contains(t) {
                    score += 1;
                }
            }
            let snippet = doc
                .content
                .lines()
                .find(|line| {
                    let ll = line.to_lowercase();
                    !line.trim().is_empty() && terms.iter().any(|t| ll.contains(t))
                })
                .or_else(|| doc.content.lines().find(|l| !l.trim().is_empty()))
                .map(|l| {
                    format!(
                        "{}: {}",
                        doc.path,
                        l.trim().chars().take(160).collect::<String>()
                    )
                });
            (score, doc, snippet)
        })
        .collect();

    scored.sort_by(|a, b| b.0.cmp(&a.0).then_with(|| a.1.path.cmp(&b.1.path)));
    let top: Vec<_> = scored.into_iter().take(4).collect();
    let paths: Vec<String> = top.iter().map(|(_, d, _)| d.path.clone()).collect();
    let citations: Vec<String> = top.iter().filter_map(|(_, _, s)| s.clone()).collect();
    let answer = format!(
        "Offline fixture response across {} loaded file(s) ({} est. tokens) for \"{}\". Most relevant files: {}.",
        pack.documents.len(),
        pack.token_estimate,
        question.trim(),
        paths.join(", ")
    );
    (answer, paths, citations)
}

pub async fn ask_with_savant(
    pack: &PackResult,
    question: &str,
    history: &[AskMessage],
    usage: &mut serde_json::Map<String, Value>,
) -> Result<(String, Vec<String>, Vec<String>), String> {
    let clean_q = question.trim();
    if clean_q.is_empty() {
        return Err("Enter a question to ask about this corpus.".to_string());
    }
    if std::env::var("CORPUS_ANALYZER").ok().as_deref() == Some("fixture") {
        return Ok(fixture_ask_answer(pack, clean_q));
    }
    let api_key = std::env::var("SUBQ_API_KEY")
        .ok()
        .filter(|s| !s.trim().is_empty())
        .ok_or_else(|| "SUBQ_API_KEY is not configured".to_string())?;
    let endpoint = std::env::var("SUBQ_API_URL")
        .unwrap_or_else(|_| "https://api.subq.ai/v1/chat/completions".to_string());
    let model = std::env::var("SUBQ_MODEL").unwrap_or_else(|_| "subq-savant-1.4".to_string());

    let instruction = "Answer the user's question using only the complete corpus provided. Be direct and specific, and cite exact file paths and short quotes. Return JSON in this shape: {\"answer\":\"...\",\"paths\":[\"exact/path\"],\"citations\":[\"exact/path: short quote\"]}";
    let mut messages = vec![
        json!({"role": "system", "content": instruction}),
        json!({"role": "user", "content": format!("Here is the complete corpus for reference:\n\n{}", pack.prompt)}),
        json!({"role": "assistant", "content": "I have read the complete corpus. Ask any question about it."}),
    ];
    let recent_start = history.len().saturating_sub(12);
    for msg in &history[recent_start..] {
        let role = if msg.role == "assistant" {
            "assistant"
        } else {
            "user"
        };
        let content = msg.content.trim();
        if !content.is_empty() {
            messages.push(json!({"role": role, "content": content}));
        }
    }
    messages.push(json!({"role": "user", "content": clean_q}));

    let estimated_prompt_tokens: usize = messages
        .iter()
        .filter_map(|message| message.get("content").and_then(Value::as_str))
        .map(char_token_estimate)
        .sum();
    if estimated_prompt_tokens + ASK_OUTPUT_BUDGET > context_limit() {
        return Err(format!(
            "Corpus and conversation are estimated at {estimated_prompt_tokens} prompt tokens plus {ASK_OUTPUT_BUDGET} output tokens, exceeding the configured context limit of {}.",
            context_limit()
        ));
    }
    usage.insert(
        "estimated_prompt_tokens".to_string(),
        json!(estimated_prompt_tokens),
    );

    let body = json!({
        "model": model,
        "messages": messages,
        "max_tokens": 8000,
        "reasoning_effort": "low"
    });

    let client = reqwest::Client::builder()
        .timeout(Duration::from_secs(900))
        .build()
        .map_err(|e| format!("Failed to build HTTP client: {e}"))?;

    let resp = client
        .post(&endpoint)
        .bearer_auth(&api_key)
        .json(&body)
        .send()
        .await
        .map_err(|e| format!("Savant request failed: {e}"))?;

    let status = resp.status();
    if !status.is_success() {
        let detail = resp.text().await.unwrap_or_default();
        return Err(format!(
            "Savant request failed with HTTP {}: {}",
            status.as_u16(),
            detail
        ));
    }

    let payload: Value = resp
        .json()
        .await
        .map_err(|e| format!("Invalid Savant JSON response: {e}"))?;

    let used_model = payload
        .get("model")
        .and_then(|v| v.as_str())
        .unwrap_or(&model)
        .to_string();
    let prompt_tokens = payload
        .get("usage")
        .and_then(|u| u.get("prompt_tokens"))
        .cloned()
        .unwrap_or(Value::Null);
    usage.insert("model".to_string(), Value::String(used_model));
    usage.insert("prompt_tokens".to_string(), prompt_tokens);

    let allowed: HashSet<String> = pack.documents.iter().map(|d| d.path.clone()).collect();
    let content = json_content(&payload)?;
    parse_ask_answer(content, Some(&allowed))
}
