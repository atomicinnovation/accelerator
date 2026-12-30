//! The JSON request `work update --criteria` reads: the criteria to tick, to
//! untick and to move, each named by its number, by part of its text or by
//! its entry in the listing of `work criteria`.

use std::path::Path;
use std::path::PathBuf;

use serde_json::Map;
use serde_json::Value;
use work::criteria::BoxState;
use work::criteria::CriteriaRequest;
use work::criteria::CriterionReference;
use work::criteria::MoveRequest;

use crate::distinct_keys;

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum RequestedChange {
    InPlace(CriteriaRequest),
    Move { to: PathBuf, request: MoveRequest },
}

/// # Errors
///
/// What is wrong with the request at `path`, naming the key or entry at
/// fault.
pub fn read(path: &Path) -> Result<RequestedChange, String> {
    let text = std::fs::read_to_string(path).map_err(|error| {
        format!("could not read {}: {error}", path.display())
    })?;
    parse(&text).map_err(|problem| format!("{}: {problem}", path.display()))
}

fn parse(text: &str) -> Result<RequestedChange, String> {
    let Value::Object(operations) = distinct_keys::parse(text)? else {
        return Err("not a JSON object".to_owned());
    };
    if let Some(unknown) = unknown_key(&operations, &["tick", "untick", "move"])
    {
        return Err(format!("unknown key '{unknown}'"));
    }
    let changes = CriteriaRequest {
        ticks: references(operations.get("tick"), "tick", "tick")?,
        unticks: references(operations.get("untick"), "untick", "untick")?,
    };
    if let Some(requested) = operations.get("move") {
        return requested_move(requested, changes);
    }
    if changes.ticks.is_empty() && changes.unticks.is_empty() {
        return Err(
            "names no criterion under 'tick', 'untick' or 'move'".to_owned()
        );
    }
    Ok(RequestedChange::InPlace(changes))
}

fn requested_move(
    requested: &Value,
    changes: CriteriaRequest,
) -> Result<RequestedChange, String> {
    let Value::Object(fields) = requested else {
        return Err("'move' is not a JSON object".to_owned());
    };
    if let Some(unknown) = unknown_key(fields, &["to", "criteria"]) {
        return Err(format!("'move': unknown key '{unknown}'"));
    }
    let to = fields
        .get("to")
        .ok_or("'move' has no 'to', the path of the follow-up")?;
    let to = visible_string_of("to", to)
        .map_err(|problem| format!("'move': {problem}"))?;
    let moves = references(fields.get("criteria"), "criteria", "move")?;
    if moves.is_empty() {
        return Err("'move' names no criterion under 'criteria'".to_owned());
    }
    Ok(RequestedChange::Move {
        to: PathBuf::from(to),
        request: MoveRequest { moves, changes },
    })
}

fn unknown_key<'a>(
    object: &'a Map<String, Value>,
    known: &[&str],
) -> Option<&'a String> {
    object.keys().find(|key| !known.contains(&key.as_str()))
}

/// The criteria `operation` names, listed in the array under `key`.
fn references(
    entries: Option<&Value>,
    key: &str,
    operation: &str,
) -> Result<Vec<CriterionReference>, String> {
    let entries = match entries {
        None => return Ok(Vec::new()),
        Some(Value::Array(entries)) => entries,
        Some(_) => return Err(format!("'{key}' is not an array")),
    };
    entries
        .iter()
        .enumerate()
        .map(|(position, entry)| {
            reference(entry).map_err(|problem| {
                format!("'{operation}' entry {}: {problem}", position + 1)
            })
        })
        .collect()
}

fn reference(entry: &Value) -> Result<CriterionReference, String> {
    const NAMINGS: &str = "name a criterion by 'number' alone, by 'matching' \
                           alone, or by 'number', 'text' and 'box' together";
    let Value::Object(fields) = entry else {
        return Err("not a JSON object".to_owned());
    };
    if let Some(unknown) =
        unknown_key(fields, &["number", "matching", "text", "box"])
    {
        return Err(format!("unknown key '{unknown}'"));
    }
    match (
        fields.get("number"),
        fields.get("matching"),
        fields.get("text"),
        fields.get("box"),
    ) {
        (Some(number), None, None, None) => {
            Ok(CriterionReference::Number(number_of(number)?))
        }
        (None, Some(part), None, None) => Ok(CriterionReference::Matching(
            visible_string_of("matching", part)?,
        )),
        (Some(number), None, Some(text), Some(tick_box)) => {
            Ok(CriterionReference::Previewed {
                number: number_of(number)?,
                text: string_of("text", text)?,
                state: box_state_of(tick_box)?,
            })
        }
        _ => Err(NAMINGS.to_owned()),
    }
}

fn number_of(value: &Value) -> Result<usize, String> {
    value
        .as_u64()
        .and_then(|number| usize::try_from(number).ok())
        .filter(|number| *number > 0)
        .ok_or_else(|| {
            format!("'number' is {value}, not a whole number from 1 up")
        })
}

fn string_of(key: &str, value: &Value) -> Result<String, String> {
    value
        .as_str()
        .map(str::to_owned)
        .ok_or_else(|| format!("'{key}' is not a string"))
}

fn visible_string_of(key: &str, value: &Value) -> Result<String, String> {
    let text = string_of(key, value)?;
    if text.trim().is_empty() {
        return Err(format!("'{key}' is blank"));
    }
    Ok(text)
}

fn box_state_of(value: &Value) -> Result<Option<BoxState>, String> {
    match value {
        Value::Null => Ok(None),
        Value::String(state) if state == "ticked" => Ok(Some(BoxState::Ticked)),
        Value::String(state) if state == "unticked" => {
            Ok(Some(BoxState::Unticked))
        }
        other => Err(format!(
            "'box' is {other}, not \"ticked\", \"unticked\" or null"
        )),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn problem(text: &str) -> String {
        match parse(text) {
            Ok(request) => format!("accepted as {request:?}"),
            Err(problem) => problem,
        }
    }

    #[test]
    fn each_way_of_naming_a_criterion_is_read() {
        assert_eq!(
            parse(
                r#"{
                    "tick": [
                        {"number": 3},
                        {"matching": "part"},
                        {"number": 1, "text": "a `b`", "box": "unticked"}
                    ],
                    "untick": [
                        {"number": 2, "text": "", "box": "ticked"},
                        {"number": 4, "text": "c", "box": null}
                    ]
                }"#
            ),
            Ok(RequestedChange::InPlace(CriteriaRequest {
                ticks: vec![
                    CriterionReference::Number(3),
                    CriterionReference::Matching("part".to_owned()),
                    CriterionReference::Previewed {
                        number: 1,
                        text: "a `b`".to_owned(),
                        state: Some(BoxState::Unticked),
                    },
                ],
                unticks: vec![
                    CriterionReference::Previewed {
                        number: 2,
                        text: String::new(),
                        state: Some(BoxState::Ticked),
                    },
                    CriterionReference::Previewed {
                        number: 4,
                        text: "c".to_owned(),
                        state: None,
                    },
                ],
            }))
        );
    }

    #[test]
    fn a_move_is_read_with_its_follow_up_and_the_other_changes() {
        assert_eq!(
            parse(
                r#"{
                    "untick": [{"number": 1}],
                    "move": {
                        "to": "drafts/later.md",
                        "criteria": [{"number": 3}, {"matching": "part"}]
                    }
                }"#
            ),
            Ok(RequestedChange::Move {
                to: PathBuf::from("drafts/later.md"),
                request: MoveRequest {
                    moves: vec![
                        CriterionReference::Number(3),
                        CriterionReference::Matching("part".to_owned()),
                    ],
                    changes: CriteriaRequest {
                        ticks: Vec::new(),
                        unticks: vec![CriterionReference::Number(1)],
                    },
                },
            })
        );
    }

    #[test]
    fn a_request_of_the_wrong_shape_names_the_key_at_fault() {
        for (request, fault) in [
            ("{", "not valid JSON"),
            ("[]", "not a JSON object"),
            ("{}", "names no criterion"),
            (r#"{"tick": [], "untick": []}"#, "names no criterion"),
            (r#"{"move": 1}"#, "'move' is not a JSON object"),
            (r#"{"move": {}}"#, "'move' has no 'to'"),
            (r#"{"move": {"to": "a.md"}}"#, "'move' names no criterion"),
            (
                r#"{"tick": [{"number": 1}],
                    "move": {"to": "a.md", "criteria": []}}"#,
                "'move' names no criterion",
            ),
            (
                r#"{"move": {"criteria": [{"number": 1}]}}"#,
                "'move' has no 'to'",
            ),
            (
                r#"{"move": {"to": " ", "criteria": [{"number": 1}]}}"#,
                "'to' is blank",
            ),
            (
                r#"{"move": {"to": 1, "criteria": [{"number": 1}]}}"#,
                "'to' is not a string",
            ),
            (
                r#"{"move": {"to": "a.md", "criteria": 1}}"#,
                "'criteria' is not an array",
            ),
            (
                r#"{"move": {"to": "a.md", "from": "b.md"}}"#,
                "unknown key 'from'",
            ),
            (
                r#"{"move": {"to": "a.md", "criteria": [{"number": 0}]}}"#,
                "'move' entry 1: 'number' is 0",
            ),
            (r#"{"moves": []}"#, "unknown key 'moves'"),
            (r#"{"tick": {"number": 1}}"#, "'tick' is not an array"),
            (r#"{"untick": null}"#, "'untick' is not an array"),
        ] {
            let problem = problem(request);
            assert!(problem.contains(fault), "{request}: {problem}");
        }
    }

    #[test]
    fn a_repeated_key_is_refused_at_any_depth() {
        for (request, key) in [
            (
                r#"{"tick": [{"number": 1}], "tick": [{"number": 2}]}"#,
                "tick",
            ),
            (r#"{"tick": [{"number": 1, "number": 2}]}"#, "number"),
        ] {
            let problem = problem(request);
            assert!(
                problem.starts_with(&format!("repeated key '{key}'")),
                "{request}: {problem}"
            );
        }
    }

    #[test]
    fn a_malformed_entry_is_named_by_its_operation_and_position() {
        for (entry, fault) in [
            ("3", "not a JSON object"),
            ("{}", "name a criterion by"),
            (r#"{"number": 1, "matching": "a"}"#, "name a criterion by"),
            (r#"{"text": "a"}"#, "name a criterion by"),
            (r#"{"text": "a", "box": null}"#, "name a criterion by"),
            (r#"{"number": 1, "text": "a"}"#, "name a criterion by"),
            (r#"{"number": 1, "box": null}"#, "name a criterion by"),
            (r#"{"number": 0}"#, "'number' is 0"),
            (r#"{"number": -1}"#, "'number' is -1"),
            (r#"{"number": 1.5}"#, "'number' is 1.5"),
            (r#"{"number": "1"}"#, "'number' is \"1\""),
            (r#"{"matching": ""}"#, "'matching' is blank"),
            (r#"{"matching": " \n\t"}"#, "'matching' is blank"),
            (r#"{"matching": 1}"#, "'matching' is not a string"),
            (
                r#"{"number": 1, "text": 1, "box": null}"#,
                "'text' is not a string",
            ),
            (
                r#"{"number": 1, "text": "a", "box": "x"}"#,
                "'box' is \"x\"",
            ),
            (r#"{"number": 1, "state": null}"#, "unknown key 'state'"),
        ] {
            let problem = problem(&format!(
                r#"{{"untick": [{{"number": 1}}, {entry}]}}"#
            ));
            assert!(
                problem.starts_with("'untick' entry 2: ")
                    && problem.contains(fault),
                "{entry}: {problem}"
            );
        }
    }
}
