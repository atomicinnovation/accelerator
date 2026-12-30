//! CLI-boundary tests for `work update --criteria`.

use std::fs;
use std::path::PathBuf;
use std::process::Command;
use std::process::Output;

use serde_json::json;
use serde_json::Value;

type TestError = Box<dyn std::error::Error>;

/// Frontmatter that `work update` would rewrite were a field to change.
const ITEM: &str = "\
---
id: 0001 # by hand
title: Search
status: ready
tags: [api, search]
relates_to: [\"work-item:0002\"]
---

# 0001: Search

## Summary

- [ ] Not a criterion

## Acceptance Criteria

### Searching

- [ ] Searches by title
- [x] Lists the
  matching items

```
- [ ] example
```

### Speed

- Is fast
- [ ] Searches by author
  - [ ] nested

## Notes

None.
";

struct Item {
    dir: tempfile::TempDir,
    content: String,
}

impl Item {
    fn holding(content: &str) -> Result<Self, TestError> {
        let dir = tempfile::Builder::new()
            .prefix("work-cli-update-criteria-")
            .tempdir()?;
        fs::create_dir(dir.path().join(".jj"))?;
        fs::create_dir(dir.path().join("work"))?;
        let item = Self {
            dir,
            content: content.to_owned(),
        };
        fs::write(item.path(), content)?;
        Ok(item)
    }

    fn path(&self) -> PathBuf {
        self.dir.path().join("work/0001-search.md")
    }

    fn work(&self, args: &[&str]) -> Result<Output, TestError> {
        Ok(Command::new(env!("CARGO_BIN_EXE_accelerator-work"))
            .args(args)
            .current_dir(self.dir.path())
            .output()?)
    }

    fn update(
        &self,
        request: &Value,
        fields: &[&str],
    ) -> Result<Output, TestError> {
        self.update_as_written(&request.to_string(), fields)
    }

    fn update_as_written(
        &self,
        request: &str,
        fields: &[&str],
    ) -> Result<Output, TestError> {
        fs::write(self.dir.path().join("request.json"), request)?;
        let command = [
            "update",
            "work/0001-search.md",
            "--criteria",
            "request.json",
        ];
        self.work(&[&command, fields].concat())
    }

    fn listed(&self) -> Result<Vec<Value>, TestError> {
        let output = self.work(&["criteria", "work/0001-search.md"])?;
        Ok(serde_json::from_slice(&output.stdout)?)
    }

    fn assert_applied(
        &self,
        output: &Output,
        expected: &str,
    ) -> Result<(), TestError> {
        assert!(output.status.success(), "{output:?}");
        assert!(output.stderr.is_empty(), "{output:?}");
        assert_eq!(fs::read_to_string(self.path())?, expected);
        Ok(())
    }

    fn assert_refused(
        &self,
        output: &Output,
        code: i32,
        parts: &[&str],
    ) -> Result<(), TestError> {
        let message = String::from_utf8(output.stderr.clone())?;
        assert_eq!(output.status.code(), Some(code), "{message}");
        for part in parts {
            assert!(message.contains(part), "{part:?} is not in: {message}");
        }
        assert_eq!(fs::read_to_string(self.path())?, self.content);
        assert_eq!(fs::read_dir(self.dir.path().join("work"))?.count(), 1);
        Ok(())
    }
}

fn first_ticked() -> String {
    ITEM.replace("[ ] Searches by title", "[x] Searches by title")
}

#[test]
fn a_tick_changes_one_byte_and_the_untick_restores_it() -> Result<(), TestError>
{
    let item = Item::holding(ITEM)?;

    let ticked = item.update(&json!({"tick": [{"number": 1}]}), &[])?;
    item.assert_applied(&ticked, &first_ticked())?;
    let unticked = item.update(&json!({"untick": [{"number": 1}]}), &[])?;
    item.assert_applied(&unticked, ITEM)
}

#[test]
fn ticks_and_unticks_apply_together_with_field_changes() -> Result<(), TestError>
{
    let item = Item::holding(ITEM)?;

    let output = item.update(
        &json!({
            "tick": [{"number": 1}, {"matching": "by author"}],
            "untick": [{"number": 2}],
        }),
        &["--set", "status=done"],
    )?;

    assert!(output.status.success(), "{output:?}");
    let changed = document::split(&fs::read_to_string(item.path())?)?;
    assert!(changed.frontmatter.contains("status: \"done\""));
    let boxes: Vec<_> = item
        .listed()?
        .iter()
        .map(|criterion| criterion["box"].clone())
        .collect();
    assert_eq!(json!(boxes), json!(["ticked", "unticked", null, "ticked"]));
    assert_eq!(
        changed.body,
        document::split(
            &first_ticked()
                .replace("[x] Lists", "[ ] Lists")
                .replace("[ ] Searches by author", "[x] Searches by author")
        )?
        .body
    );
    Ok(())
}

#[test]
fn one_operation_that_is_refused_stops_every_other() -> Result<(), TestError> {
    let item = Item::holding(ITEM)?;

    let bad_reference = item.update(
        &json!({"tick": [{"number": 1}, {"number": 9}]}),
        &["--set", "status=done"],
    )?;
    item.assert_refused(&bad_reference, 1, &["E_CRITERION_NOT_FOUND"])?;
    let bad_key =
        item.update(&json!({"tick": [{"number": 1}]}), &["--set", "tags=api"])?;
    item.assert_refused(&bad_key, 1, &["'tags' is not a valid --set target"])
}

#[test]
fn a_criterion_already_ticked_does_not_stop_the_rest() -> Result<(), TestError>
{
    let item = Item::holding(ITEM)?;

    let output = item.update(
        &json!({"tick": [{"number": 1}, {"number": 2}, {"number": 4}]}),
        &[],
    )?;

    item.assert_applied(
        &output,
        &first_ticked()
            .replace("[ ] Searches by author", "[x] Searches by author"),
    )
}

#[test]
fn a_request_that_changes_nothing_writes_nothing() -> Result<(), TestError> {
    let item = Item::holding(ITEM)?;
    let modified = fs::metadata(item.path())?.modified()?;

    let output = item.update(
        &json!({"tick": [{"number": 2}], "untick": [{"number": 1}]}),
        &["--set", "status=ready", "--add-tag", "api"],
    )?;

    item.assert_applied(&output, ITEM)?;
    assert_eq!(fs::metadata(item.path())?.modified()?, modified);
    Ok(())
}

#[test]
fn a_field_value_that_is_already_there_keeps_the_frontmatter_as_written(
) -> Result<(), TestError> {
    for field in [
        ["--add-tag", "api"],
        ["--remove-tag", "web"],
        ["--append", "relates_to=work-item:0002"],
        ["--remove", "relates_to=work-item:0009"],
        ["--set", "status=ready"],
    ] {
        let item = Item::holding(ITEM)?;

        let output = item.update(&json!({"tick": [{"number": 1}]}), &field)?;

        item.assert_applied(&output, &first_ticked())?;
    }
    Ok(())
}

#[test]
fn a_change_elsewhere_since_the_listing_does_not_count() -> Result<(), TestError>
{
    let item = Item::holding(ITEM)?;
    let previewed = item.listed()?[0].clone();
    let edited = ITEM
        .replace("None.", "Some.")
        .replace("### Searching\n", "### Searching\n\n- [ ] Added above");
    fs::write(item.path(), &edited)?;

    let output = item.update(&json!({"tick": [previewed]}), &[])?;

    item.assert_applied(
        &output,
        &edited.replace("[ ] Searches by title", "[x] Searches by title"),
    )
}

#[test]
fn an_entry_of_the_listing_names_its_criterion_whatever_its_text_holds(
) -> Result<(), TestError> {
    let text = r#"Given `a`, "b" and 'c', when $(d), then \"#;
    let content =
        format!("## Acceptance Criteria\n\n- [ ] Given `a`\n- [ ] {text}\n");
    let item = Item::holding(&content)?;
    let listing = item.work(&["criteria", "work/0001-search.md"])?;
    let listing = String::from_utf8(listing.stdout)?;
    let entry = listing.lines().nth(2).ok_or("no second entry")?;

    let output =
        item.update_as_written(&format!("{{\"tick\": [{entry}]}}"), &[])?;

    item.assert_applied(
        &output,
        &content.replace(&format!("[ ] {text}"), &format!("[x] {text}")),
    )
}

#[test]
fn each_refusal_names_the_item_the_cause_and_the_remedy(
) -> Result<(), TestError> {
    let preview = |number: usize, text: &str, state: &str| json!({"number": number, "text": text, "box": state});
    for (request, code, parts) in [
        (
            json!({"tick": [{"number": 9}]}),
            1,
            vec![
                "E_CRITERION_NOT_FOUND",
                "no criterion 9",
                "accelerator work criteria work/0001-search.md",
            ],
        ),
        (
            json!({"tick": [{"matching": "BY TITLE"}]}),
            1,
            vec!["E_CRITERION_NOT_FOUND", "BY TITLE", "case"],
        ),
        (
            json!({"tick": [{"matching": "Searches by"}]}),
            1,
            vec![
                "E_CRITERION_AMBIGUOUS",
                "by its number",
                "\n    1. [ ] Searches by title\n",
                "\n    4. [ ] Searches by author\n",
            ],
        ),
        (
            json!({"tick": [preview(2, "Gone", "unticked")]}),
            4,
            vec![
                "E_CRITERION_CHANGED",
                "[ ] Gone",
                "2. [x] Lists the matching items",
                "preview",
            ],
        ),
        (
            json!({"tick": [preview(9, "Gone", "unticked")]}),
            4,
            vec!["E_CRITERION_CHANGED", "no criterion 9"],
        ),
        (
            json!({"tick": [preview(1, "Searches by title", "ticked")]}),
            4,
            vec!["E_CRITERION_CHANGED", "1. [ ] Searches by title"],
        ),
        (
            json!({
                "tick": [{"number": 1}],
                "untick": [{"matching": "by title"}]
            }),
            1,
            vec!["E_CRITERION_CONFLICT", "Searches by title", "two requests"],
        ),
        (
            json!({"untick": [{"number": 3}]}),
            1,
            vec!["E_CRITERION_NO_BOX", "3. Is fast", "Leave it out"],
        ),
        (
            json!({"tick": [{"number": 0}]}),
            2,
            vec![
                "E_CRITERIA_REQUEST",
                "request.json",
                "'tick' entry 1",
                "accelerator work update --help",
            ],
        ),
    ] {
        let item = Item::holding(ITEM)?;

        let output = item.update(&request, &[])?;

        item.assert_refused(
            &output,
            code,
            &[parts, vec!["Error: E_", "0001-search.md"]].concat(),
        )?;
    }
    Ok(())
}

#[test]
fn an_item_without_the_section_is_refused() -> Result<(), TestError> {
    let item = Item::holding("---\nid: \"0001\"\n---\n\n# An item\n")?;

    let output = item.update(&json!({"tick": [{"number": 1}]}), &[])?;

    item.assert_refused(
        &output,
        1,
        &["E_CRITERIA_SECTION_MISSING", "0001-search.md"],
    )
}

#[test]
fn frontmatter_that_never_closes_is_reported_before_the_criteria(
) -> Result<(), TestError> {
    let item = Item::holding(
        "---\nid: \"0001\"\n\n## Acceptance Criteria\n\n- [ ] a\n",
    )?;

    let output = item.update(&json!({"tick": [{"number": 1}]}), &[])?;

    item.assert_refused(&output, 1, &["unterminated frontmatter"])
}

#[test]
fn a_request_file_that_is_missing_or_not_json_is_refused(
) -> Result<(), TestError> {
    let item = Item::holding(ITEM)?;

    let missing = item.work(&[
        "update",
        "work/0001-search.md",
        "--criteria",
        "absent.json",
    ])?;
    item.assert_refused(
        &missing,
        2,
        &["E_CRITERIA_REQUEST", "could not read absent.json"],
    )?;
    let malformed = item.update_as_written("tick 1", &[])?;
    item.assert_refused(
        &malformed,
        2,
        &["E_CRITERIA_REQUEST", "not valid JSON"],
    )
}

#[test]
fn of_two_causes_the_first_is_reported() -> Result<(), TestError> {
    for (request, fields, code) in [
        (
            json!({"tick": [{"number": 9}]}),
            vec!["--set", "id=0002"],
            "own-identity (id) cannot be changed",
        ),
        (
            json!({"tick": [{"number": 3}, {"number": 9}]}),
            vec![],
            "E_CRITERION_NOT_FOUND",
        ),
        (
            json!({"tick": [{"number": 3}], "untick": [{"number": 3}]}),
            vec![],
            "E_CRITERION_CONFLICT",
        ),
    ] {
        let item = Item::holding(ITEM)?;

        let output = item.update(&request, &fields)?;

        item.assert_refused(&output, 1, &[code])?;
    }
    Ok(())
}

#[test]
fn a_criteria_request_is_neither_pushed_nor_an_accepted_rewrite(
) -> Result<(), TestError> {
    let item = Item::holding(ITEM)?;

    for flag in ["--push", "--accept-rewrite"] {
        let output = item.update(&json!({"tick": [{"number": 1}]}), &[flag])?;

        item.assert_refused(&output, 2, &["cannot be used with"])?;
    }
    Ok(())
}
