//! The JSON request `work update --criteria` reads: the criteria to tick and
//! to untick, each named by its number, by part of its text or by its entry
//! in the listing of `work criteria`.

use std::path::Path;

use serde_json::Map;
use serde_json::Value;
use work::criteria::BoxState;
use work::criteria::CriteriaRequest;
use work::criteria::CriterionReference;

use crate::distinct_keys;

/// # Errors
///
/// What is wrong with the request at `path`, naming the key or entry at
/// fault.
pub fn read(path: &Path) -> Result<CriteriaRequest, String> {
    let text = std::fs::read_to_string(path).map_err(|error| {
        format!("could not read {}: {error}", path.display())
    })?;
    parse(&text).map_err(|problem| format!("{}: {problem}", path.display()))
}

fn parse(text: &str) -> Result<CriteriaRequest, String> {
    let Value::Object(operations) = distinct_keys::parse(text)? else {
        return Err("not a JSON object".to_owned());
    };
    if let Some(unknown) = unknown_key(&operations, &["tick", "untick"]) {
        return Err(format!("unknown key '{unknown}'"));
    }
    let request = CriteriaRequest {
        ticks: references(&operations, "tick")?,
        unticks: references(&operations, "untick")?,
    };
    if request.ticks.is_empty() && request.unticks.is_empty() {
        return Err("names no criterion under 'tick' or 'untick'".to_owned());
    }
    Ok(request)
}

fn unknown_key<'a>(
    object: &'a Map<String, Value>,
    known: &[&str],
) -> Option<&'a String> {
    object.keys().find(|key| !known.contains(&key.as_str()))
}

fn references(
    operations: &Map<String, Value>,
    operation: &str,
) -> Result<Vec<CriterionReference>, String> {
    let entries = match operations.get(operation) {
        None => return Ok(Vec::new()),
        Some(Value::Array(entries)) => entries,
        Some(_) => return Err(format!("'{operation}' is not an array")),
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
        (None, Some(part), None, None) => {
            Ok(CriterionReference::Matching(part_of_a_text(part)?))
        }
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

fn part_of_a_text(value: &Value) -> Result<String, String> {
    let part = string_of("matching", value)?;
    if part.trim().is_empty() {
        return Err("'matching' is blank".to_owned());
    }
    Ok(part)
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
            Ok(CriteriaRequest {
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
            (r#"{"move": {}}"#, "unknown key 'move'"),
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
