//! CLI-boundary tests for `work update --criteria`.

use std::fs;
use std::os::unix::fs::PermissionsExt as _;
use std::path::Path;
use std::path::PathBuf;
use std::process::Child;
use std::process::Command;
use std::process::Output;
use std::process::Stdio;
use std::time::Duration;
use std::time::Instant;

use corpus::lock::ExclusiveLock as _;
use corpus::lock::LockName;
use corpus_adapters::LockdirLock;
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
fn every_criterion_is_ticked_together_with_a_status_change(
) -> Result<(), TestError> {
    let item = Item::holding(&ITEM.replace("- Is fast\n", ""))?;

    let output = item
        .update(&json!({"tick": item.listed()?}), &["--set", "status=done"])?;

    assert!(output.status.success(), "{output:?}");
    let boxes: Vec<_> = item
        .listed()?
        .iter()
        .map(|criterion| criterion["box"].clone())
        .collect();
    assert_eq!(json!(boxes), json!(["ticked", "ticked", "ticked"]));
    let changed = document::split(&fs::read_to_string(item.path())?)?;
    assert!(changed.frontmatter.contains("status: \"done\""));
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
            vec![
                "E_CRITERION_CONFLICT",
                "both ticks and unticks",
                "Searches by title",
                "Drop one of the two",
            ],
        ),
        (
            json!({"untick": [{"number": 3}]}),
            1,
            vec![
                "E_CRITERION_NO_BOX",
                "3. Is fast",
                "Leave it out",
                "put `[ ]` after its list marker",
            ],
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

/// Frontmatter that `work update` would rewrite were it to render it.
const LATER: &str = "\
---
id: draft-k7mq3x # by hand
title: Later
---

# Later

## Acceptance Criteria

- [ ] Exports the items

## Notes

None.
";

const SIBLING: &str = "work/0002-later.md";
const DRAFT: &str = "work/drafts/draft-k7mq3x-later.md";

fn move_to(follow_up: &str, criteria: &Value) -> Value {
    json!({"move": {"to": follow_up, "criteria": criteria}})
}

fn without_the_second() -> String {
    ITEM.replace("- [x] Lists the\n  matching items\n", "")
}

fn later_with_the_second() -> String {
    LATER.replace(
        "Exports the items\n",
        "Exports the items\n- [x] Lists the\n  matching items\n",
    )
}

/// An item and the follow-up that takes its criteria.
struct Pair {
    item: Item,
    follow_up: PathBuf,
}

impl Pair {
    fn holding(
        source: &str,
        follow_up: &str,
        content: &str,
    ) -> Result<Self, TestError> {
        let item = Item::holding(source)?;
        let follow_up = item.dir.path().join(follow_up);
        fs::create_dir_all(follow_up.parent().ok_or("no parent")?)?;
        fs::write(&follow_up, content)?;
        Ok(Self { item, follow_up })
    }

    fn assert_hold(
        &self,
        source: &str,
        follow_up: &str,
    ) -> Result<(), TestError> {
        assert_eq!(fs::read_to_string(self.item.path())?, source);
        assert_eq!(fs::read_to_string(&self.follow_up)?, follow_up);
        assert_no_lock_is_left(self.item.dir.path())
    }

    fn assert_moved(
        &self,
        output: &Output,
        source: &str,
        follow_up: &str,
    ) -> Result<(), TestError> {
        assert!(output.status.success(), "{output:?}");
        assert!(output.stderr.is_empty(), "{output:?}");
        self.assert_hold(source, follow_up)
    }
}

fn assert_no_lock_is_left(dir: &Path) -> Result<(), TestError> {
    for entry in fs::read_dir(dir)? {
        let path = entry?.path();
        assert!(
            path.extension().is_none_or(|kind| kind != "lockdir"),
            "{} is left",
            path.display()
        );
        if path.is_dir() {
            assert_no_lock_is_left(&path)?;
        }
    }
    Ok(())
}

fn assert_reported(
    output: &Output,
    code: i32,
    parts: &[&str],
) -> Result<(), TestError> {
    let message = String::from_utf8(output.stderr.clone())?;
    assert_eq!(output.status.code(), Some(code), "{message}");
    for part in parts {
        assert!(message.contains(part), "{part:?} is not in: {message}");
    }
    Ok(())
}

#[test]
fn a_criterion_moves_to_a_sibling_or_to_a_draft() -> Result<(), TestError> {
    for follow_up in [SIBLING, DRAFT] {
        let pair = Pair::holding(ITEM, follow_up, LATER)?;

        let output = pair
            .item
            .update(&move_to(follow_up, &json!([{"number": 2}])), &[])?;

        pair.assert_moved(
            &output,
            &without_the_second(),
            &later_with_the_second(),
        )?;
    }
    Ok(())
}

#[test]
fn a_move_applies_with_ticks_and_field_changes() -> Result<(), TestError> {
    let pair = Pair::holding(ITEM, SIBLING, LATER)?;

    let output = pair.item.update(
        &json!({
            "tick": [{"number": 1}],
            "move": {"to": SIBLING, "criteria": [{"matching": "Lists"}]},
        }),
        &["--set", "status=done"],
    )?;

    assert!(output.status.success(), "{output:?}");
    let source = document::split(&fs::read_to_string(pair.item.path())?)?;
    assert!(source.frontmatter.contains("status: \"done\""));
    assert_eq!(
        source.body,
        document::split(
            &without_the_second()
                .replace("[ ] Searches by title", "[x] Searches by title")
        )?
        .body
    );
    assert_eq!(
        fs::read_to_string(&pair.follow_up)?,
        later_with_the_second()
    );
    Ok(())
}

#[test]
fn a_follow_up_is_the_same_item_however_its_path_is_spelt(
) -> Result<(), TestError> {
    let pair = Pair::holding(ITEM, SIBLING, LATER)?;
    let dir = pair.item.dir.path();
    std::os::unix::fs::symlink(dir.join("work"), dir.join("linked"))?;

    let through_a_link = pair.item.update(
        &move_to("linked/0002-later.md", &json!([{"number": 2}])),
        &[],
    )?;
    pair.assert_moved(
        &through_a_link,
        &without_the_second(),
        &later_with_the_second(),
    )?;

    let dotted = pair.item.update(
        &move_to("./work/../work/0002-later.md", &json!([{"number": 1}])),
        &[],
    )?;
    assert!(dotted.status.success(), "{dotted:?}");
    assert!(fs::read_to_string(&pair.follow_up)?
        .contains("- [ ] Searches by title\n"));
    Ok(())
}

#[test]
fn a_follow_up_can_be_a_bare_file_name() -> Result<(), TestError> {
    let pair = Pair::holding(ITEM, "0002-later.md", LATER)?;

    let output = pair
        .item
        .update(&move_to("0002-later.md", &json!([{"number": 2}])), &[])?;

    pair.assert_moved(&output, &without_the_second(), &later_with_the_second())
}

#[test]
fn a_change_in_place_touches_no_other_file() -> Result<(), TestError> {
    let pair = Pair::holding(ITEM, SIBLING, LATER)?;
    let modified = fs::metadata(&pair.follow_up)?.modified()?;

    let output = pair.item.update(&json!({"tick": [{"number": 1}]}), &[])?;

    pair.assert_moved(&output, &first_ticked(), LATER)?;
    assert_eq!(fs::metadata(&pair.follow_up)?.modified()?, modified);
    Ok(())
}

#[test]
fn a_refused_move_changes_neither_item() -> Result<(), TestError> {
    let second = || json!([{"number": 2}]);
    let holding =
        |criterion: &str| LATER.replace("- [ ] Exports the items\n", criterion);
    for (follow_up, request, code, parts) in [
        (
            LATER.to_owned(),
            json!({
                "tick": [{"number": 3}],
                "move": {"to": SIBLING, "criteria": second()},
            }),
            1,
            vec!["E_CRITERION_NO_BOX", "3. Is fast"],
        ),
        (
            LATER.to_owned(),
            move_to(SIBLING, &json!([{"number": 9}])),
            1,
            vec!["E_CRITERION_NOT_FOUND", "no criterion 9"],
        ),
        (
            LATER.to_owned(),
            json!({
                "tick": [{"number": 2}],
                "move": {"to": SIBLING, "criteria": second()},
            }),
            1,
            vec![
                "E_CRITERION_CONFLICT",
                "2. [x] Lists the matching items",
                "Tick or untick it first, list the criteria again, then \
                 move it",
            ],
        ),
        (
            "---\nid: \"0002\"\n---\n\n# Later\n".to_owned(),
            move_to(SIBLING, &second()),
            1,
            vec!["E_CRITERIA_SECTION_MISSING", "0002-later.md has no"],
        ),
        (
            holding("- [x] Lists the matching items\n"),
            move_to(SIBLING, &second()),
            4,
            vec![
                "E_CRITERION_DUPLICATE",
                "0002-later.md already holds",
                "merge them by hand",
            ],
        ),
        (
            holding("```\nnever closed\n"),
            move_to(SIBLING, &second()),
            1,
            vec![
                "E_CRITERION_MISPLACED",
                "Lists the matching items",
                "0002-later.md",
            ],
        ),
        (
            "## Acceptance Criteria\n\n- [ ] a\n".to_owned(),
            move_to(SIBLING, &second()),
            1,
            vec![
                "E_FOLLOW_UP_NOT_FOUND",
                "0002-later.md has no frontmatter",
                "Name another",
            ],
        ),
        (
            LATER.to_owned(),
            json!({"move": {"to": SIBLING}}),
            2,
            vec!["E_CRITERIA_REQUEST", "'move' names no criterion"],
        ),
    ] {
        let pair = Pair::holding(ITEM, SIBLING, &follow_up)?;

        let output = pair.item.update(&request, &["--set", "status=done"])?;

        assert_reported(
            &output,
            code,
            &[parts, vec!["Error: ", "work/000"]].concat(),
        )?;
        pair.assert_hold(ITEM, &follow_up)?;
    }
    Ok(())
}

#[test]
fn a_follow_up_with_broken_frontmatter_is_named_and_kept(
) -> Result<(), TestError> {
    for (frontmatter, problem) in [
        ("---\ntitle: Later\n", "unterminated frontmatter"),
        ("---\n- a\n---\n", "frontmatter is not a mapping"),
        ("---\ntitle: [a\n---\n", "frontmatter"),
    ] {
        let follow_up = format!("{frontmatter}\n## Acceptance Criteria\n");
        let pair = Pair::holding(ITEM, SIBLING, &follow_up)?;

        let output = pair
            .item
            .update(&move_to(SIBLING, &json!([{"number": 2}])), &[])?;

        assert_reported(&output, 1, &["to work/0002-later.md", problem])?;
        pair.assert_hold(ITEM, &follow_up)?;
    }
    Ok(())
}

#[test]
fn a_criterion_out_of_place_is_named_as_the_unchanged_files_hold_it(
) -> Result<(), TestError> {
    for (section, moved, parts) in [
        (
            "- [ ] one\n- [ ] two\n\nProse.\n\n  - [x] three\n",
            3,
            [
                "criterion \"3. [x] three\" of work/0001-search.md",
                "in work/0002-later.md",
                "indentation",
            ],
        ),
        (
            "Prose.\n1. [ ] one\n2. [ ] two\n",
            1,
            [
                "criterion \"2. [ ] two\" of work/0001-search.md",
                "in work/0001-search.md",
                "a missing blank line",
            ],
        ),
    ] {
        let source = format!("## Acceptance Criteria\n\n{section}");
        let pair = Pair::holding(&source, SIBLING, LATER)?;

        let output = pair
            .item
            .update(&move_to(SIBLING, &json!([{"number": moved}])), &[])?;

        assert_reported(
            &output,
            1,
            &[&["E_CRITERION_MISPLACED"], &parts[..]].concat(),
        )?;
        pair.assert_hold(&source, LATER)?;
    }
    Ok(())
}

#[test]
fn a_listed_text_now_at_several_other_numbers_is_not_guessed(
) -> Result<(), TestError> {
    let content = "## Acceptance Criteria\n\n- [ ] Same\n- [x] Same\n";
    let item = Item::holding(content)?;

    let output = item.update(
        &json!({
            "tick": [{"number": 3, "text": "Same", "box": "unticked"}]
        }),
        &[],
    )?;

    item.assert_refused(
        &output,
        4,
        &[
            "E_CRITERION_CHANGED",
            "\"3. [ ] Same\" of work/0001-search.md",
            "no longer at that number",
            "\n    1. [ ] Same\n    2. [x] Same\n",
            "preview again",
        ],
    )
}

#[test]
fn two_moved_criteria_with_one_text_are_refused() -> Result<(), TestError> {
    let twins = "## Acceptance Criteria\n\n- [ ] Same\n- [ ] Same\n";
    let pair = Pair::holding(twins, SIBLING, LATER)?;

    let output = pair.item.update(
        &move_to(SIBLING, &json!([{"number": 1}, {"number": 2}])),
        &[],
    )?;

    assert_reported(
        &output,
        4,
        &[
            "E_CRITERION_DUPLICATE",
            "criteria 1 and 2",
            "0001-search.md",
        ],
    )?;
    pair.assert_hold(twins, LATER)
}

#[test]
fn a_follow_up_that_is_no_file_is_refused_and_nothing_is_created(
) -> Result<(), TestError> {
    for absent in [DRAFT, "work"] {
        let item = Item::holding(ITEM)?;

        let output =
            item.update(&move_to(absent, &json!([{"number": 2}])), &[])?;

        item.assert_refused(
            &output,
            1,
            &["E_FOLLOW_UP_NOT_FOUND", "0001-search.md", absent, "Create"],
        )?;
    }
    Ok(())
}

#[test]
fn an_item_is_not_its_own_follow_up_however_it_is_spelt(
) -> Result<(), TestError> {
    let item = Item::holding(ITEM)?;
    let dir = item.dir.path();
    fs::create_dir(dir.join("links"))?;
    std::os::unix::fs::symlink(item.path(), dir.join("links/soft.md"))?;
    fs::hard_link(item.path(), dir.join("links/hard.md"))?;

    for same in [
        "work/0001-search.md",
        "./work/../work/0001-search.md",
        "links/soft.md",
        "links/hard.md",
    ] {
        let output =
            item.update(&move_to(same, &json!([{"number": 2}])), &[])?;

        item.assert_refused(
            &output,
            1,
            &["E_FOLLOW_UP_IS_SOURCE", "0001-search.md", "another item"],
        )?;
    }
    Ok(())
}

#[test]
fn a_source_that_cannot_be_read_is_reported_as_for_any_update(
) -> Result<(), TestError> {
    let pair = Pair::holding(ITEM, SIBLING, LATER)?;
    fs::remove_file(pair.item.path())?;

    let output = pair
        .item
        .update(&move_to(SIBLING, &json!([{"number": 2}])), &[])?;

    assert_reported(&output, 1, &["could not read work/0001-search.md"])?;
    assert_eq!(fs::read_to_string(&pair.follow_up)?, LATER);
    Ok(())
}

#[test]
fn a_symbolic_link_to_an_item_is_refused_and_its_file_named(
) -> Result<(), TestError> {
    let second = json!([{"number": 2}]);
    let work = |dir: &Path, name: &str| dir.join("work").join(name);
    for (file, link, request) in [
        (
            "0001-search.md",
            "0001-real.md",
            json!({"tick": [{"number": 1}]}),
        ),
        ("0001-search.md", "0001-real.md", move_to(SIBLING, &second)),
        ("0002-later.md", "0002-real.md", move_to(SIBLING, &second)),
    ] {
        let pair = Pair::holding(ITEM, SIBLING, LATER)?;
        let dir = pair.item.dir.path();
        let (named, real) = (work(dir, file), work(dir, link));
        fs::rename(&named, &real)?;
        std::os::unix::fs::symlink(link, &named)?;

        let output = pair.item.update(&request, &["--set", "status=done"])?;

        let real = real.canonicalize()?;
        assert_reported(
            &output,
            1,
            &[
                &format!("E_ITEM_IS_LINK: work/{file} is a symbolic link"),
                &format!("Name {} instead", real.display()),
            ],
        )?;
        pair.assert_hold(ITEM, LATER)?;
        assert!(named.is_symlink(), "the link was replaced");
    }
    Ok(())
}

#[test]
fn an_item_in_a_linked_directory_is_ticked() -> Result<(), TestError> {
    let item = Item::holding(ITEM)?;
    let dir = item.dir.path();
    std::os::unix::fs::symlink(dir.join("work"), dir.join("linked"))?;
    fs::write(
        dir.join("request.json"),
        json!({"tick": [{"number": 1}]}).to_string(),
    )?;

    let output = item.work(&[
        "update",
        "linked/0001-search.md",
        "--criteria",
        "request.json",
    ])?;

    item.assert_applied(&output, &first_ticked())
}

#[test]
fn a_source_that_cannot_be_written_leaves_both_items_as_they_were(
) -> Result<(), TestError> {
    let pair = Pair::holding(ITEM, DRAFT, LATER)?;
    let source_dir = pair.item.dir.path().join("work");
    let writable = |mode| {
        fs::set_permissions(&source_dir, fs::Permissions::from_mode(mode))
    };

    let output = moved_after(&pair, DRAFT, || writable(0o555));
    writable(0o755)?;

    assert_reported(
        &output?,
        1,
        &["E_MOVE_UNDONE", "0001-search.md", DRAFT, "ermission denied"],
    )?;
    assert_eq!(fs::read_to_string(pair.item.path())?, ITEM);
    assert_eq!(fs::read_to_string(&pair.follow_up)?, LATER);
    Ok(())
}

#[test]
fn an_interrupted_move_is_finished_by_following_its_message(
) -> Result<(), TestError> {
    let pair = Pair::holding(ITEM, SIBLING, &later_with_the_second())?;
    let request = move_to(SIBLING, &json!([{"number": 2}]));

    let refused = pair.item.update(&request, &[])?;

    assert_reported(
        &refused,
        4,
        &[
            "E_CRITERION_DUPLICATE",
            "delete criterion 2 from work/0002-later.md and run the move \
             again",
        ],
    )?;
    pair.assert_hold(ITEM, &later_with_the_second())?;

    fs::write(&pair.follow_up, LATER)?;
    let moved = pair.item.update(&request, &[])?;

    pair.assert_moved(&moved, &without_the_second(), &later_with_the_second())
}

fn start_move(
    dir: &Path,
    source: &str,
    follow_up: &str,
    request: &str,
) -> Result<Child, TestError> {
    let request_file = dir.join(request);
    fs::write(
        &request_file,
        move_to(follow_up, &json!([{"number": 1}])).to_string(),
    )?;
    Ok(Command::new(env!("CARGO_BIN_EXE_accelerator-work"))
        .args(["update", source, "--criteria", request])
        .current_dir(dir)
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()?)
}

/// The output of a move that began while the follow-up was locked, and in
/// whose wait for that lock `meddle` changed the follow-up.
fn moved_after(
    pair: &Pair,
    follow_up: &str,
    meddle: impl FnOnce() -> std::io::Result<()>,
) -> Result<Output, TestError> {
    const PATIENCE: Duration = Duration::from_secs(60);

    let dir = pair.item.dir.path();
    let held = LockdirLock::new(dir.join("work"))
        .acquire(&LockName::ForFile(pair.follow_up.clone()))?;
    let mut child =
        start_move(dir, "work/0001-search.md", follow_up, "request.json")?;
    let source_lock = dir.join("work/0001-search.md.lockdir");
    let started = Instant::now();
    while !source_lock.exists() {
        if started.elapsed() > PATIENCE || child.try_wait()?.is_some() {
            let _ = child.kill();
            return Err(format!(
                "the move never waited: {:?}",
                child.wait_with_output()?
            )
            .into());
        }
        std::thread::sleep(Duration::from_millis(5));
    }
    meddle()?;
    drop(held);
    Ok(child.wait_with_output()?)
}

#[test]
fn an_edit_of_the_follow_up_before_its_lock_is_free_is_kept(
) -> Result<(), TestError> {
    let pair = Pair::holding(ITEM, SIBLING, LATER)?;
    let edited = LATER.replace("None.", "Edited meanwhile.");

    let output =
        moved_after(&pair, SIBLING, || fs::write(&pair.follow_up, &edited))?;

    pair.assert_moved(
        &output,
        &ITEM.replace("- [ ] Searches by title\n", ""),
        &edited.replace(
            "Exports the items\n",
            "Exports the items\n- [ ] Searches by title\n",
        ),
    )
}

#[test]
fn a_follow_up_deleted_before_its_lock_is_free_is_not_found(
) -> Result<(), TestError> {
    let pair = Pair::holding(ITEM, SIBLING, LATER)?;

    let output =
        moved_after(&pair, SIBLING, || fs::remove_file(&pair.follow_up))?;

    assert_reported(&output, 1, &["E_FOLLOW_UP_NOT_FOUND", SIBLING])?;
    assert_eq!(fs::read_to_string(pair.item.path())?, ITEM);
    assert!(!pair.follow_up.exists());
    Ok(())
}

#[test]
fn two_opposite_moves_at_one_time_both_finish() -> Result<(), TestError> {
    let source = "---\nid: \"0001\"\n---\n\n## Acceptance Criteria\n\n\
                  - [ ] from one\n- [ ] stays in one\n";
    let follow_up = "---\nid: \"0002\"\n---\n\n## Acceptance Criteria\n\n\
                     - [ ] from two\n- [ ] stays in two\n";
    let pair = Pair::holding(source, SIBLING, follow_up)?;
    let dir = pair.item.dir.path();

    let forth = start_move(dir, "work/0001-search.md", SIBLING, "forth.json")?;
    let back = start_move(dir, SIBLING, "work/0001-search.md", "back.json")?;
    let outputs = [forth.wait_with_output()?, back.wait_with_output()?];

    assert!(
        outputs.iter().all(|output| output.status.success()),
        "{outputs:?}"
    );
    pair.assert_hold(
        &source.replace(
            "- [ ] from one\n- [ ] stays in one\n",
            "- [ ] stays in one\n- [ ] from two\n",
        ),
        &follow_up.replace(
            "- [ ] from two\n- [ ] stays in two\n",
            "- [ ] stays in two\n- [ ] from one\n",
        ),
    )
}
