//! PreToolUse hook of restart-02's second test (test2), the same in both arms; a static executable so that it
//! depends on nothing in the trial container (no interpreter, no shared library, no shell: the CLI spawns it in
//! exec form). It does what bash_foreground_timeout.py did: a foreground Bash call that gives no `timeout`
//! (or a null one) gets `timeout: 120000`, the CLI's own default, so that it is moved to the background after
//! two minutes although BASH_DEFAULT_TIMEOUT_MS is 2000000000 (test-v2.md §23, §24). Every other call, and any
//! input that cannot be read, gets no output; the exit status is always 0, so the hook never blocks a call.

use serde_json::{json, Map, Value};
use std::io::{Read, Write};

const FOREGROUND_TIMEOUT_MS: u64 = 120000;

/// Python's truth value of a JSON value (the hook's earlier Python version used `if value:`).
fn truthy(value: &Value) -> bool {
    match value {
        Value::Null => false,
        Value::Bool(b) => *b,
        Value::Number(n) => n.as_f64().map_or(true, |f| f != 0.0),
        Value::String(s) => !s.is_empty(),
        Value::Array(a) => !a.is_empty(),
        Value::Object(o) => !o.is_empty(),
    }
}

fn decision(event: &Value) -> Option<Value> {
    let event = event.as_object()?;
    if event.get("tool_name")?.as_str()? != "Bash" {
        return None;
    }
    let input: &Map<String, Value> = event.get("tool_input")?.as_object()?;
    if !input.get("timeout").map_or(true, Value::is_null) || input.get("run_in_background").map_or(false, truthy) {
        return None;
    }
    let mut updated = input.clone();
    updated.insert("timeout".to_string(), json!(FOREGROUND_TIMEOUT_MS));
    Some(json!({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "allow",
                                       "updatedInput": Value::Object(updated)}}))
}

fn main() {
    let mut text = String::new();
    if std::io::stdin().read_to_string(&mut text).is_err() {
        return;
    }
    let Ok(event) = serde_json::from_str::<Value>(&text) else { return };
    if let Some(result) = decision(&event) {
        let mut out = std::io::stdout();
        let _ = out.write_all(result.to_string().as_bytes());
        let _ = out.flush();
    }
}
