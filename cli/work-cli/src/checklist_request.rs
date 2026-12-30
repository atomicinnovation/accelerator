//! The JSON request `work update --checklists` reads: the checklist items to
//! tick, to untick and to move, each named by its section and by its number, by
//! part of its text or by its entry in the listing of `work checklists`.

use std::path::Path;
use std::path::PathBuf;

use corpus::checklists::BoxState;
use corpus::checklists::SectionReference;
use serde_json::Map;
use serde_json::Value;
use work::checklists::BoxChanges;
use work::checklists::ItemNaming;
use work::checklists::ItemReference;
use work::checklists::MoveRequest;

use crate::distinct_keys;

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum RequestedChange {
    InPlace(BoxChanges),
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
    let changes = BoxChanges {
        ticks: references(operations.get("tick"), "tick", "tick")?,
        unticks: references(operations.get("untick"), "untick", "untick")?,
    };
    if let Some(requested) = operations.get("move") {
        return requested_move(requested, changes);
    }
    if changes.ticks.is_empty() && changes.unticks.is_empty() {
        return Err("names no item under 'tick', 'untick' or 'move'".to_owned());
    }
    Ok(RequestedChange::InPlace(changes))
}

fn requested_move(
    requested: &Value,
    changes: BoxChanges,
) -> Result<RequestedChange, String> {
    let Value::Object(fields) = requested else {
        return Err("'move' is not a JSON object".to_owned());
    };
    if let Some(unknown) = unknown_key(fields, &["to", "items"]) {
        return Err(format!("'move': unknown key '{unknown}'"));
    }
    let to = fields.get("to").ok_or(
        "'move' has no 'to', the 'path' and 'section' of the follow-up",
    )?;
    let (to, target) =
        target_of(to).map_err(|problem| format!("'move', 'to': {problem}"))?;
    let moves = references(fields.get("items"), "items", "move")?;
    if moves.is_empty() {
        return Err("'move' names no item under 'items'".to_owned());
    }
    Ok(RequestedChange::Move {
        to,
        request: MoveRequest {
            moves,
            target,
            changes,
        },
    })
}

fn target_of(to: &Value) -> Result<(PathBuf, SectionReference), String> {
    let Value::Object(fields) = to else {
        return Err(
            "not a JSON object with a 'path' and a 'section'".to_owned()
        );
    };
    if let Some(unknown) = unknown_key(fields, &["path", "section"]) {
        return Err(format!("unknown key '{unknown}'"));
    }
    let path = fields
        .get("path")
        .ok_or("has no 'path', the file of the follow-up")?;
    Ok((
        PathBuf::from(visible_string_of("path", path)?),
        section_of(fields)?,
    ))
}

fn unknown_key<'a>(
    object: &'a Map<String, Value>,
    known: &[&str],
) -> Option<&'a String> {
    object.keys().find(|key| !known.contains(&key.as_str()))
}

/// The items `operation` names, listed in the array under `key`.
fn references(
    entries: Option<&Value>,
    key: &str,
    operation: &str,
) -> Result<Vec<ItemReference>, String> {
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

fn reference(entry: &Value) -> Result<ItemReference, String> {
    let Value::Object(fields) = entry else {
        return Err("not a JSON object".to_owned());
    };
    if let Some(unknown) =
        unknown_key(fields, &["section", "number", "matching", "text", "box"])
    {
        return Err(format!("unknown key '{unknown}'"));
    }
    Ok(ItemReference {
        section: section_of(fields)?,
        item: naming_of(fields)?,
    })
}

fn section_of(fields: &Map<String, Value>) -> Result<SectionReference, String> {
    match fields.get("section") {
        None => Err("has no 'section', the reference that `work checklists` \
                     gives a section"
            .to_owned()),
        Some(Value::Null) => Err("'section' is null, as no reference names \
                                  that section alone. Give it a heading with \
                                  a name of its own, and list the checklists \
                                  again"
            .to_owned()),
        Some(section) => string_of("section", section)?
            .parse()
            .map_err(|_| format!("'section' is {section}, not a reference")),
    }
}

fn naming_of(fields: &Map<String, Value>) -> Result<ItemNaming, String> {
    const NAMINGS: &str = "beside its 'section', name an item by 'number' \
                           alone, by 'matching' alone, or by 'number', \
                           'text' and 'box' together";
    match (
        fields.get("number"),
        fields.get("matching"),
        fields.get("text"),
        fields.get("box"),
    ) {
        (Some(number), None, None, None) => {
            Ok(ItemNaming::Number(number_of(number)?))
        }
        (None, Some(part), None, None) => {
            Ok(ItemNaming::Matching(visible_string_of("matching", part)?))
        }
        (Some(number), None, Some(text), Some(tick_box)) => {
            Ok(ItemNaming::Previewed {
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

    fn within(section: &str, item: ItemNaming) -> ItemReference {
        ItemReference {
            section: reference_to(section),
            item,
        }
    }

    fn reference_to(section: &str) -> SectionReference {
        section
            .parse()
            .unwrap_or_else(|_| unreachable!("{section} is no reference"))
    }

    #[test]
    fn each_way_of_naming_an_item_is_read() {
        assert_eq!(
            parse(
                r#"{
                    "tick": [
                        {"section": "a", "number": 3},
                        {"section": "b/c", "matching": "part"},
                        {
                            "box": "unticked",
                            "number": 1,
                            "section": "a",
                            "text": "a `b`"
                        }
                    ],
                    "untick": [
                        {
                            "section": "null",
                            "number": 2,
                            "text": "",
                            "box": "ticked"
                        },
                        {"section": "a", "number": 4, "text": "c", "box": null}
                    ]
                }"#
            ),
            Ok(RequestedChange::InPlace(BoxChanges {
                ticks: vec![
                    within("a", ItemNaming::Number(3)),
                    within("b/c", ItemNaming::Matching("part".to_owned())),
                    within(
                        "a",
                        ItemNaming::Previewed {
                            number: 1,
                            text: "a `b`".to_owned(),
                            state: Some(BoxState::Unticked),
                        }
                    ),
                ],
                unticks: vec![
                    within(
                        "null",
                        ItemNaming::Previewed {
                            number: 2,
                            text: String::new(),
                            state: Some(BoxState::Ticked),
                        }
                    ),
                    within(
                        "a",
                        ItemNaming::Previewed {
                            number: 4,
                            text: "c".to_owned(),
                            state: None,
                        }
                    ),
                ],
            }))
        );
    }

    #[test]
    fn a_move_is_read_with_its_target_and_the_other_changes() {
        assert_eq!(
            parse(
                r#"{
                    "untick": [{"section": "a", "number": 1}],
                    "move": {
                        "to": {"path": "drafts/later.md", "section": "b/c"},
                        "items": [
                            {"section": "a", "number": 3},
                            {"section": "d", "matching": "part"}
                        ]
                    }
                }"#
            ),
            Ok(RequestedChange::Move {
                to: PathBuf::from("drafts/later.md"),
                request: MoveRequest {
                    moves: vec![
                        within("a", ItemNaming::Number(3)),
                        within("d", ItemNaming::Matching("part".to_owned())),
                    ],
                    target: reference_to("b/c"),
                    changes: BoxChanges {
                        ticks: Vec::new(),
                        unticks: vec![within("a", ItemNaming::Number(1))],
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
            ("{}", "names no item"),
            (r#"{"tick": [], "untick": []}"#, "names no item"),
            (r#"{"moves": []}"#, "unknown key 'moves'"),
            (r#"{"tick": {"number": 1}}"#, "'tick' is not an array"),
            (r#"{"untick": null}"#, "'untick' is not an array"),
        ] {
            let problem = problem(request);
            assert!(problem.contains(fault), "{request}: {problem}");
        }
    }

    #[test]
    fn a_malformed_move_names_the_key_at_fault() {
        const TO: &str = r#""to": {"path": "a.md", "section": "b"}"#;
        const ITEMS: &str = r#""items": [{"section": "a", "number": 1}]"#;

        for (fields, fault) in [
            (String::new(), "'move' has no 'to'"),
            (ITEMS.to_owned(), "'move' has no 'to'"),
            (TO.to_owned(), "'move' names no item"),
            (format!(r#"{TO}, "items": []"#), "'move' names no item"),
            (format!(r#"{TO}, "items": 1"#), "'items' is not an array"),
            (format!(r#"{TO}, "from": "b.md""#), "unknown key 'from'"),
            (
                format!(r#"{TO}, "items": [{{"section": "a", "number": 0}}]"#),
                "'move' entry 1: 'number' is 0",
            ),
            (
                format!(r#"{ITEMS}, "to": "a.md""#),
                "'to': not a JSON object with a 'path' and a 'section'",
            ),
            (
                format!(r#"{ITEMS}, "to": {{"section": "b"}}"#),
                "'to': has no 'path'",
            ),
            (
                format!(r#"{ITEMS}, "to": {{"path": " ", "section": "b"}}"#),
                "'to': 'path' is blank",
            ),
            (
                format!(r#"{ITEMS}, "to": {{"path": 1, "section": "b"}}"#),
                "'to': 'path' is not a string",
            ),
            (
                format!(r#"{ITEMS}, "to": {{"path": "a.md"}}"#),
                "'to': has no 'section'",
            ),
            (
                format!(
                    r#"{ITEMS}, "to": {{"path": "a.md", "section": null}}"#
                ),
                "'to': 'section' is null",
            ),
            (
                format!(r#"{ITEMS}, "to": {{"path": "a.md", "item": 1}}"#),
                "'to': unknown key 'item'",
            ),
        ] {
            let problem = problem(&format!(r#"{{"move": {{{fields}}}}}"#));
            assert!(problem.contains(fault), "{fields}: {problem}");
        }
        assert!(problem(r#"{"move": 1}"#).contains("'move' is not a JSON"));
        assert!(problem(&format!(
            r#"{{"tick": [{{"section": "a", "number": 1}}], "move": {{{TO}}}}}"#
        ))
        .contains("'move' names no item"));
    }

    #[test]
    fn a_repeated_key_is_refused_at_any_depth() {
        for (request, key) in [
            (
                r#"{
                    "tick": [{"section": "a", "number": 1}],
                    "tick": [{"section": "a", "number": 2}]
                }"#,
                "tick",
            ),
            (
                r#"{"tick": [{"section": "a", "number": 1, "number": 2}]}"#,
                "number",
            ),
            (
                r#"{"tick": [{"section": "a", "section": "b", "number": 1}]}"#,
                "section",
            ),
            (
                r#"{"move": {
                    "to": {"path": "a.md", "path": "b.md", "section": "a"},
                    "items": [{"section": "a", "number": 1}]
                }}"#,
                "path",
            ),
        ] {
            let problem = problem(request);
            assert!(
                problem.starts_with(&format!("repeated key '{key}'")),
                "{request}: {problem}"
            );
        }
    }

    fn assert_second_entry_is_refused(entry: &str, fault: &str) {
        let problem = problem(&format!(
            r#"{{"untick": [{{"section": "a", "number": 1}}, {entry}]}}"#
        ));
        assert!(
            problem.starts_with("'untick' entry 2: ")
                && problem.contains(fault),
            "{entry}: {problem}"
        );
    }

    #[test]
    fn a_malformed_entry_is_named_by_its_operation_and_position() {
        for (naming, fault) in [
            ("", "name an item by"),
            (r#", "number": 1, "matching": "a""#, "name an item by"),
            (r#", "text": "a""#, "name an item by"),
            (r#", "text": "a", "box": null"#, "name an item by"),
            (r#", "number": 1, "text": "a""#, "name an item by"),
            (r#", "number": 1, "box": null"#, "name an item by"),
            (r#", "number": 0"#, "'number' is 0"),
            (r#", "number": -1"#, "'number' is -1"),
            (r#", "number": 1.5"#, "'number' is 1.5"),
            (r#", "number": "1""#, "'number' is \"1\""),
            (r#", "matching": """#, "'matching' is blank"),
            (r#", "matching": " \n\t""#, "'matching' is blank"),
            (r#", "matching": 1"#, "'matching' is not a string"),
            (
                r#", "number": 1, "text": 1, "box": null"#,
                "'text' is not a string",
            ),
            (
                r#", "number": 1, "text": "a", "box": "x""#,
                "'box' is \"x\"",
            ),
            (r#", "number": 1, "state": null"#, "unknown key 'state'"),
        ] {
            assert_second_entry_is_refused(
                &format!(r#"{{"section": "a"{naming}}}"#),
                fault,
            );
        }
        assert_second_entry_is_refused("3", "not a JSON object");
    }

    #[test]
    fn an_entry_without_a_usable_section_says_so() {
        for (entry, fault) in [
            (r#"{"number": 1}"#, "has no 'section'"),
            (
                r#"{"number": 1, "section": null}"#,
                "Give it a heading with a name of its own",
            ),
            (
                r#"{"number": 1, "section": 1}"#,
                "'section' is not a string",
            ),
            (
                r#"{"number": 1, "section": ""}"#,
                "'section' is \"\", not a reference",
            ),
            (
                r#"{"number": 1, "section": "a/"}"#,
                "'section' is \"a/\", not a reference",
            ),
        ] {
            assert_second_entry_is_refused(entry, fault);
        }
    }
}
