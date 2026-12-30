//! CLI-boundary tests for `work update --checklists`.

use std::fs;
use std::io::Write as _;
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

- [ ] Agreed with the team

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

fn at(section: &str, number: usize) -> Value {
    json!({"section": section, "number": number})
}

fn part_of(section: &str, text: &str) -> Value {
    json!({"section": section, "matching": text})
}

struct Item {
    dir: tempfile::TempDir,
    content: String,
}

impl Item {
    fn holding(content: &str) -> Result<Self, TestError> {
        let dir = tempfile::Builder::new()
            .prefix("work-cli-update-checklists-")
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
            "--checklists",
            "request.json",
        ];
        self.work(&[&command, fields].concat())
    }

    /// The items that the listing gives, of every section with a box.
    fn listed(&self) -> Result<Vec<Value>, TestError> {
        let output = self.work(&["checklists", "work/0001-search.md"])?;
        let sections: Vec<Value> = serde_json::from_slice(&output.stdout)?;
        Ok(sections
            .iter()
            .filter_map(|section| section["items"].as_array())
            .flatten()
            .cloned()
            .collect())
    }

    fn boxes(&self) -> Result<Value, TestError> {
        let items = self.listed()?;
        Ok(items.iter().map(|item| item["box"].clone()).collect())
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

    let ticked = item.update(&json!({"tick": [at("searching", 1)]}), &[])?;
    item.assert_applied(&ticked, &first_ticked())?;
    let unticked =
        item.update(&json!({"untick": [at("searching", 1)]}), &[])?;
    item.assert_applied(&unticked, ITEM)
}

#[test]
fn ticks_and_unticks_apply_together_with_field_changes() -> Result<(), TestError>
{
    let item = Item::holding(ITEM)?;

    let output = item.update(
        &json!({
            "tick": [at("searching", 1), part_of("speed", "by author")],
            "untick": [at("searching", 2)],
        }),
        &["--set", "status=done"],
    )?;

    assert!(output.status.success(), "{output:?}");
    let changed = document::split(&fs::read_to_string(item.path())?)?;
    assert!(changed.frontmatter.contains("status: \"done\""));
    assert_eq!(
        item.boxes()?,
        json!(["unticked", "ticked", "unticked", null, "ticked"])
    );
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
fn every_item_is_ticked_together_with_a_status_change() -> Result<(), TestError>
{
    let item = Item::holding(&ITEM.replace("- Is fast\n", ""))?;

    let output = item
        .update(&json!({"tick": item.listed()?}), &["--set", "status=done"])?;

    assert!(output.status.success(), "{output:?}");
    assert_eq!(
        item.boxes()?,
        json!(["ticked", "ticked", "ticked", "ticked"])
    );
    let changed = document::split(&fs::read_to_string(item.path())?)?;
    assert!(changed.frontmatter.contains("status: \"done\""));
    Ok(())
}

#[test]
fn one_operation_that_is_refused_stops_every_other() -> Result<(), TestError> {
    let item = Item::holding(ITEM)?;

    let bad_reference = item.update(
        &json!({"tick": [at("searching", 1), at("searching", 9)]}),
        &["--set", "status=done"],
    )?;
    item.assert_refused(&bad_reference, 1, &["E_CHECKLIST_ITEM_NOT_FOUND"])?;
    let bad_key = item.update(
        &json!({"tick": [at("searching", 1)]}),
        &["--set", "tags=api"],
    )?;
    item.assert_refused(&bad_key, 1, &["'tags' is not a valid --set target"])
}

#[test]
fn an_item_already_ticked_does_not_stop_the_rest() -> Result<(), TestError> {
    let item = Item::holding(ITEM)?;

    let output = item.update(
        &json!({"tick": [at("searching", 1), at("searching", 2), at("speed", 2)]}),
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
        &json!({"tick": [at("searching", 2)], "untick": [at("searching", 1)]}),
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

        let output =
            item.update(&json!({"tick": [at("searching", 1)]}), &field)?;

        item.assert_applied(&output, &first_ticked())?;
    }
    Ok(())
}

#[test]
fn a_change_elsewhere_since_the_listing_does_not_count() -> Result<(), TestError>
{
    let item = Item::holding(ITEM)?;
    let previewed = item.listed()?[1].clone();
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
fn an_entry_of_the_listing_names_its_item_whatever_its_text_holds(
) -> Result<(), TestError> {
    let text = r#"Given `a`, "b" and 'c', when $(d), then \"#;
    let content =
        format!("## Acceptance Criteria\n\n- [ ] Given `a`\n- [ ] {text}\n");
    let item = Item::holding(&content)?;
    let listing = item.work(&["checklists", "work/0001-search.md"])?;
    let listing = String::from_utf8(listing.stdout)?;
    let entry = listing.lines().nth(3).ok_or("no second entry")?;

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
    let preview = |number: usize, text: &str, state: &str| {
        json!({
            "section": "searching",
            "number": number,
            "text": text,
            "box": state
        })
    };
    for (request, code, parts) in [
        (
            json!({"tick": [at("searching", 9)]}),
            1,
            vec![
                "E_CHECKLIST_ITEM_NOT_FOUND",
                "section 'searching' of work/0001-search.md has no item 9",
                "`accelerator work checklists work/0001-search.md --section \
                 searching`",
            ],
        ),
        (
            json!({"tick": [part_of("searching", "BY TITLE")]}),
            1,
            vec!["E_CHECKLIST_ITEM_NOT_FOUND", "BY TITLE", "case"],
        ),
        (
            json!({"tick": [part_of("searching", "s ")]}),
            1,
            vec![
                "E_CHECKLIST_ITEM_AMBIGUOUS",
                "by its number",
                "\n    searching 1. [ ] Searches by title\n",
                "\n    searching 2. [x] Lists the matching items\n",
            ],
        ),
        (
            json!({"tick": [preview(2, "Gone", "unticked")]}),
            4,
            vec![
                "E_CHECKLIST_ITEM_CHANGED",
                "[ ] Gone",
                "searching 2. [x] Lists the matching items",
                "preview",
            ],
        ),
        (
            json!({"tick": [preview(9, "Gone", "unticked")]}),
            4,
            vec!["E_CHECKLIST_ITEM_CHANGED", "there is no item 9 now"],
        ),
        (
            json!({"tick": [preview(1, "Searches by title", "ticked")]}),
            4,
            vec![
                "E_CHECKLIST_ITEM_CHANGED",
                "searching 1. [ ] Searches by title",
            ],
        ),
        (
            json!({
                "tick": [at("searching", 1)],
                "untick": [part_of("searching", "by title")]
            }),
            1,
            vec![
                "E_CHECKLIST_ITEM_CONFLICT",
                "both ticks and unticks",
                "Searches by title",
                "Drop one of the two",
            ],
        ),
        (
            json!({"untick": [at("speed", 1)]}),
            1,
            vec![
                "E_CHECKLIST_ITEM_NO_BOX",
                "speed 1. Is fast",
                "Leave it out",
                "put `[ ]` after its list marker",
            ],
        ),
        (
            json!({"tick": [at("searching", 0)]}),
            2,
            vec![
                "E_CHECKLIST_REQUEST",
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
fn a_work_item_without_the_section_is_refused() -> Result<(), TestError> {
    let item = Item::holding("---\nid: \"0001\"\n---\n\n# An item\n")?;

    let output = item.update(&json!({"tick": [at("searching", 1)]}), &[])?;

    item.assert_refused(&output, 1, &["E_SECTION_NOT_FOUND", "0001-search.md"])
}

#[test]
fn frontmatter_that_never_closes_is_reported_before_the_checklists(
) -> Result<(), TestError> {
    let item = Item::holding(
        "---\nid: \"0001\"\n\n## Acceptance Criteria\n\n- [ ] a\n",
    )?;

    let output = item.update(&json!({"tick": [at("searching", 1)]}), &[])?;

    item.assert_refused(&output, 1, &["unterminated frontmatter"])
}

#[test]
fn a_request_file_that_is_missing_or_not_json_is_refused(
) -> Result<(), TestError> {
    let item = Item::holding(ITEM)?;

    let missing = item.work(&[
        "update",
        "work/0001-search.md",
        "--checklists",
        "absent.json",
    ])?;
    item.assert_refused(
        &missing,
        2,
        &["E_CHECKLIST_REQUEST", "could not read absent.json"],
    )?;
    let malformed = item.update_as_written("tick 1", &[])?;
    item.assert_refused(
        &malformed,
        2,
        &["E_CHECKLIST_REQUEST", "not valid JSON"],
    )
}

#[test]
fn of_two_causes_the_first_is_reported() -> Result<(), TestError> {
    for (request, fields, code) in [
        (
            json!({"tick": [at("searching", 9)]}),
            vec!["--set", "id=0002"],
            "own-identity (id) cannot be changed",
        ),
        (
            json!({"tick": [at("speed", 1), at("searching", 9)]}),
            vec![],
            "E_CHECKLIST_ITEM_NOT_FOUND",
        ),
        (
            json!({"tick": [at("speed", 1)], "untick": [at("speed", 1)]}),
            vec![],
            "E_CHECKLIST_ITEM_CONFLICT",
        ),
    ] {
        let item = Item::holding(ITEM)?;

        let output = item.update(&request, &fields)?;

        item.assert_refused(&output, 1, &[code])?;
    }
    Ok(())
}

#[test]
fn a_checklist_request_is_neither_pushed_nor_an_accepted_rewrite(
) -> Result<(), TestError> {
    let item = Item::holding(ITEM)?;

    for flag in ["--push", "--accept-rewrite"] {
        let output =
            item.update(&json!({"tick": [at("searching", 1)]}), &[flag])?;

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

fn move_to(follow_up: &str, items: &Value) -> Value {
    json!({"move": {
        "to": {"path": follow_up, "section": "acceptance-criteria"},
        "items": items
    }})
}

fn with_ticks(mut request: Value, ticks: Value) -> Value {
    request["tick"] = ticks;
    request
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

/// A work item and the follow-up that takes its items.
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
fn an_item_moves_to_a_sibling_or_to_a_draft() -> Result<(), TestError> {
    for follow_up in [SIBLING, DRAFT] {
        let pair = Pair::holding(ITEM, follow_up, LATER)?;

        let output = pair
            .item
            .update(&move_to(follow_up, &json!([at("searching", 2)])), &[])?;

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
        &with_ticks(
            move_to(SIBLING, &json!([part_of("searching", "Lists")])),
            json!([at("searching", 1)]),
        ),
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
        &move_to("linked/0002-later.md", &json!([at("searching", 2)])),
        &[],
    )?;
    pair.assert_moved(
        &through_a_link,
        &without_the_second(),
        &later_with_the_second(),
    )?;

    let dotted = pair.item.update(
        &move_to("./work/../work/0002-later.md", &json!([at("searching", 1)])),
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
        .update(&move_to("0002-later.md", &json!([at("searching", 2)])), &[])?;

    pair.assert_moved(&output, &without_the_second(), &later_with_the_second())
}

#[test]
fn a_change_in_place_touches_no_other_file() -> Result<(), TestError> {
    let pair = Pair::holding(ITEM, SIBLING, LATER)?;
    let modified = fs::metadata(&pair.follow_up)?.modified()?;

    let output = pair
        .item
        .update(&json!({"tick": [at("searching", 1)]}), &[])?;

    pair.assert_moved(&output, &first_ticked(), LATER)?;
    assert_eq!(fs::metadata(&pair.follow_up)?.modified()?, modified);
    Ok(())
}

#[test]
fn a_refused_move_changes_neither_item() -> Result<(), TestError> {
    let second = || json!([at("searching", 2)]);
    let holding = |item: &str| LATER.replace("- [ ] Exports the items\n", item);
    for (follow_up, request, code, parts) in [
        (
            LATER.to_owned(),
            with_ticks(move_to(SIBLING, &second()), json!([at("speed", 1)])),
            1,
            vec!["E_CHECKLIST_ITEM_NO_BOX", "speed 1. Is fast"],
        ),
        (
            LATER.to_owned(),
            move_to(SIBLING, &json!([at("searching", 9)])),
            1,
            vec!["E_CHECKLIST_ITEM_NOT_FOUND", "has no item 9"],
        ),
        (
            LATER.to_owned(),
            with_ticks(move_to(SIBLING, &second()), second()),
            1,
            vec![
                "E_CHECKLIST_ITEM_CONFLICT",
                "searching 2. [x] Lists the matching items",
                "Tick or untick it first, list the checklists again, then \
                 move it",
            ],
        ),
        (
            "---\nid: \"0002\"\n---\n\n# Later\n".to_owned(),
            move_to(SIBLING, &second()),
            1,
            vec!["E_SECTION_NOT_FOUND", "0002-later.md has no"],
        ),
        (
            holding("- [x] Lists the matching items\n"),
            move_to(SIBLING, &second()),
            4,
            vec![
                "E_CHECKLIST_ITEM_DUPLICATE",
                "0002-later.md already holds",
                "merge them by hand",
            ],
        ),
        (
            holding("```\nnever closed\n"),
            move_to(SIBLING, &second()),
            1,
            vec![
                "E_CHECKLIST_ITEM_MISPLACED",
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
            move_to(SIBLING, &json!([])),
            2,
            vec!["E_CHECKLIST_REQUEST", "'move' names no item"],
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
            .update(&move_to(SIBLING, &json!([at("searching", 2)])), &[])?;

        assert_reported(&output, 1, &["to work/0002-later.md", problem])?;
        pair.assert_hold(ITEM, &follow_up)?;
    }
    Ok(())
}

#[test]
fn a_file_with_a_lone_carriage_return_is_named_and_kept(
) -> Result<(), TestError> {
    let garbled = "---\nid: 1\n---\n## Acceptance Criteria\n\ntext\r- [ ] a\r\
                   - [ ] b\n- [ ] c\n";
    let first_two =
        json!([at("acceptance-criteria", 1), at("acceptance-criteria", 2)]);
    for (source, follow_up, request, named) in [
        (
            garbled,
            LATER,
            move_to(SIBLING, &first_two),
            "line 6 of work/0001-search.md",
        ),
        (
            ITEM,
            garbled,
            move_to(SIBLING, &json!([at("searching", 2)])),
            "line 6 of work/0002-later.md",
        ),
        (
            garbled,
            LATER,
            json!({"tick": first_two}),
            "line 6 of work/0001-search.md",
        ),
    ] {
        let pair = Pair::holding(source, SIBLING, follow_up)?;

        let output = pair.item.update(&request, &[])?;

        assert_reported(
            &output,
            1,
            &[named, "a carriage return without a line feed"],
        )?;
        pair.assert_hold(source, follow_up)?;
    }
    Ok(())
}

#[test]
fn an_item_out_of_place_is_named_as_the_unchanged_files_hold_it(
) -> Result<(), TestError> {
    for (section, moved, parts) in [
        (
            "- [ ] one\n- [ ] two\n\nProse.\n\n  - [x] three\n",
            3,
            [
                "item \"acceptance-criteria 3. [x] three\" of work/0001-search.md",
                "in work/0002-later.md",
                "indentation",
            ],
        ),
        (
            "Prose.\n1. [ ] one\n2. [ ] two\n",
            1,
            [
                "item \"acceptance-criteria 2. [ ] two\" of work/0001-search.md",
                "in work/0001-search.md",
                "a missing blank line",
            ],
        ),
    ] {
        let source = format!("## Acceptance Criteria\n\n{section}");
        let pair = Pair::holding(&source, SIBLING, LATER)?;

        let output = pair
            .item
            .update(&move_to(SIBLING, &json!([at("acceptance-criteria", moved)])), &[])?;

        assert_reported(
            &output,
            1,
            &[&["E_CHECKLIST_ITEM_MISPLACED"], &parts[..]].concat(),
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
            "tick": [{
                "section": "acceptance-criteria",
                "number": 3,
                "text": "Same",
                "box": "unticked"
            }]
        }),
        &[],
    )?;

    item.assert_refused(
        &output,
        4,
        &[
            "E_CHECKLIST_ITEM_CHANGED",
            "\"acceptance-criteria 3. [ ] Same\" of work/0001-search.md",
            "no longer at that number",
            "\n    acceptance-criteria 1. [ ] Same\n    \
             acceptance-criteria 2. [x] Same\n",
            "preview again",
        ],
    )
}

#[test]
fn two_moved_items_with_one_text_are_refused() -> Result<(), TestError> {
    let twins = "## Acceptance Criteria\n\n- [ ] Same\n- [ ] Same\n";
    let pair = Pair::holding(twins, SIBLING, LATER)?;

    let output = pair.item.update(
        &move_to(
            SIBLING,
            &json!([
                at("acceptance-criteria", 1),
                at("acceptance-criteria", 2)
            ]),
        ),
        &[],
    )?;

    assert_reported(
        &output,
        4,
        &[
            "E_CHECKLIST_ITEM_DUPLICATE",
            "item 1 of acceptance-criteria and item 2 of",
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
            item.update(&move_to(absent, &json!([at("searching", 2)])), &[])?;

        item.assert_refused(
            &output,
            1,
            &[
                "E_FOLLOW_UP_NOT_FOUND",
                "0001-search.md",
                absent,
                "Correct the path (a relative one starts at the working \
                 directory), or create the item first.",
            ],
        )?;
    }
    Ok(())
}

#[test]
fn a_follow_up_that_is_there_but_cannot_be_read_says_why(
) -> Result<(), TestError> {
    let pair = Pair::holding(ITEM, SIBLING, LATER)?;
    fs::write(&pair.follow_up, [0xff, 0xfe])?;

    let output = pair
        .item
        .update(&move_to(SIBLING, &json!([at("searching", 2)])), &[])?;

    assert_reported(
        &output,
        1,
        &[
            "cannot move checklist items of work/0001-search.md to \
             work/0002-later.md",
            "valid UTF-8",
        ],
    )?;
    assert_eq!(fs::read_to_string(pair.item.path())?, ITEM);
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
            item.update(&move_to(same, &json!([at("searching", 2)])), &[])?;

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
        .update(&move_to(SIBLING, &json!([at("searching", 2)])), &[])?;

    assert_reported(&output, 1, &["could not read work/0001-search.md"])?;
    assert_eq!(fs::read_to_string(&pair.follow_up)?, LATER);
    Ok(())
}

#[test]
fn a_symbolic_link_to_an_item_is_refused_and_its_file_named(
) -> Result<(), TestError> {
    let second = json!([at("searching", 2)]);
    let work = |dir: &Path, name: &str| dir.join("work").join(name);
    for (file, link, request) in [
        (
            "0001-search.md",
            "0001-real.md",
            json!({"tick": [at("searching", 1)]}),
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
        json!({"tick": [at("searching", 1)]}).to_string(),
    )?;

    let output = item.work(&[
        "update",
        "linked/0001-search.md",
        "--checklists",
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
    let request = move_to(SIBLING, &json!([at("searching", 2)]));

    let refused = pair.item.update(&request, &[])?;

    assert_reported(
        &refused,
        4,
        &[
            "E_CHECKLIST_ITEM_DUPLICATE",
            "delete item 2 of acceptance-criteria from work/0002-later.md \
             and run the move again",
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
    moved: &Value,
) -> Result<Child, TestError> {
    start(dir, source, request, &move_to(follow_up, &json!([moved])))
}

fn start(
    dir: &Path,
    source: &str,
    request: &str,
    content: &Value,
) -> Result<Child, TestError> {
    fs::write(dir.join(request), content.to_string())?;
    Ok(Command::new(env!("CARGO_BIN_EXE_accelerator-work"))
        .args(["update", source, "--checklists", request])
        .current_dir(dir)
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()?)
}

/// Reading a pipe waits for its writer, which stops the tick between its
/// reading and its writing.
#[test]
fn a_tick_holds_the_lock_of_its_work_item_while_it_reads(
) -> Result<(), TestError> {
    let item = Item::holding(ITEM)?;
    let path = item.path();
    fs::remove_file(&path)?;
    assert!(Command::new("mkfifo").arg(&path).status()?.success());
    let mut child = start(
        item.dir.path(),
        "work/0001-search.md",
        "request.json",
        &json!({"tick": [at("searching", 1)]}),
    )?;

    let pipe = path.clone();
    let writer = std::thread::spawn(move || {
        fs::OpenOptions::new().write(true).open(pipe)
    });
    wait_for(&mut child, || writer.is_finished())?;
    let is_locked = path.with_extension("md.lockdir").exists();
    let mut pipe = writer.join().map_err(|_| "the writer panicked")??;
    pipe.write_all(ITEM.as_bytes())?;
    drop(pipe);
    let output = child.wait_with_output()?;

    assert!(is_locked, "the work item was read without its lock");
    item.assert_applied(&output, &first_ticked())
}

/// Waits until `started` holds of the command that `child` runs.
fn wait_for(
    child: &mut Child,
    started: impl Fn() -> bool,
) -> Result<(), TestError> {
    const PATIENCE: Duration = Duration::from_secs(60);

    let began = Instant::now();
    while !started() {
        if began.elapsed() > PATIENCE || child.try_wait()?.is_some() {
            let _ = child.kill();
            return Err("the command never came to wait".into());
        }
        std::thread::sleep(Duration::from_millis(5));
    }
    Ok(())
}

/// The output of a move that began while the follow-up was locked, and in
/// whose wait for that lock `meddle` changed the follow-up.
fn moved_after(
    pair: &Pair,
    follow_up: &str,
    meddle: impl FnOnce() -> std::io::Result<()>,
) -> Result<Output, TestError> {
    let dir = pair.item.dir.path();
    let held = LockdirLock::new(dir.join("work"))
        .acquire(&LockName::ForFile(pair.follow_up.clone()))?;
    let mut child = start_move(
        dir,
        "work/0001-search.md",
        follow_up,
        "request.json",
        &at("searching", 1),
    )?;
    let source_lock = dir.join("work/0001-search.md.lockdir");
    wait_for(&mut child, || source_lock.exists())?;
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

    let first = at("acceptance-criteria", 1);
    let forth =
        start_move(dir, "work/0001-search.md", SIBLING, "forth.json", &first)?;
    let back =
        start_move(dir, SIBLING, "work/0001-search.md", "back.json", &first)?;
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

#[test]
fn entries_of_two_sections_go_from_the_listing_into_one_request(
) -> Result<(), TestError> {
    let item = Item::holding(ITEM)?;
    let listed = item.listed()?;

    let output = item.update(
        &json!({"tick": [listed[4], listed[0]], "untick": [listed[2]]}),
        &[],
    )?;

    item.assert_applied(
        &output,
        &ITEM
            .replace("[ ] Agreed", "[x] Agreed")
            .replace("[x] Lists", "[ ] Lists")
            .replace("[ ] Searches by author", "[x] Searches by author"),
    )
}

#[test]
fn an_item_is_named_within_its_section_only() -> Result<(), TestError> {
    for (reference, code, parts) in [
        (
            part_of("speed", "by title"),
            1,
            vec!["E_CHECKLIST_ITEM_NOT_FOUND", "section 'speed'"],
        ),
        (
            json!({
                "section": "speed",
                "number": 1,
                "text": "Searches by title",
                "box": "unticked"
            }),
            4,
            vec!["E_CHECKLIST_ITEM_CHANGED", "speed 1. Is fast"],
        ),
        (
            at("notes", 1),
            1,
            vec!["E_CHECKLIST_ITEM_NOT_FOUND", "section 'notes'"],
        ),
    ] {
        let item = Item::holding(ITEM)?;

        let output = item.update(&json!({"tick": [reference]}), &[])?;

        item.assert_refused(&output, code, &parts)?;
    }
    Ok(())
}

#[test]
fn a_section_that_a_reference_does_not_name_alone_is_refused(
) -> Result<(), TestError> {
    let item = Item::holding(
        "# Search\n\n## One\n\n### Notes\n\n- [ ] a\n\n## Two\n\n### Notes\n",
    )?;

    let ambiguous = item.update(&json!({"tick": [at("notes", 1)]}), &[])?;
    item.assert_refused(
        &ambiguous,
        1,
        &[
            "E_SECTION_AMBIGUOUS: 'notes' fits several sections of \
             work/0001-search.md",
            "\n    search/one/notes (line 5)\n    search/two/notes (line 11)\n",
        ],
    )?;
    let missing = item.update(&json!({"tick": [at("three", 1)]}), &[])?;
    item.assert_refused(
        &missing,
        1,
        &[
            "E_SECTION_NOT_FOUND: work/0001-search.md has no section 'three'",
            "\n    search\n    one\n    one/notes\n    two\n    two/notes\n",
        ],
    )?;

    let full =
        item.update(&json!({"tick": [at("search/one/notes", 1)]}), &[])?;
    item.assert_applied(&full, &item.content.replace("[ ]", "[x]"))
}

#[test]
fn an_entry_with_no_section_or_a_null_one_is_refused() -> Result<(), TestError>
{
    let item = Item::holding("# ???\n\n- [ ] a\n")?;

    let without = item.update(&json!({"tick": [{"number": 1}]}), &[])?;
    item.assert_refused(
        &without,
        2,
        &["E_CHECKLIST_REQUEST", "'tick' entry 1: has no 'section'"],
    )?;
    let null = item.update(&json!({"tick": item.listed()?}), &[])?;
    item.assert_refused(
        &null,
        2,
        &[
            "E_CHECKLIST_REQUEST",
            "'section' is null",
            "a heading with a name of its own",
        ],
    )
}

#[test]
fn a_section_whose_heading_is_null_is_named_by_that_text(
) -> Result<(), TestError> {
    let content = "# Null\n\n- [ ] a\n";
    let item = Item::holding(content)?;

    let output = item.update(&json!({"tick": item.listed()?}), &[])?;

    item.assert_applied(&output, &content.replace("[ ]", "[x]"))
}

#[test]
fn a_target_that_the_follow_up_does_not_have_is_not_created(
) -> Result<(), TestError> {
    let follow_up = LATER.replace("## Acceptance Criteria", "## Parity");
    let pair = Pair::holding(ITEM, SIBLING, &follow_up)?;

    let output = pair
        .item
        .update(&move_to(SIBLING, &json!([at("searching", 2)])), &[])?;

    assert_reported(
        &output,
        1,
        &[
            "E_SECTION_NOT_FOUND: work/0002-later.md has no section \
             'acceptance-criteria'. Use one of",
            "\n    later\n    parity\n    notes\nA move creates no section",
        ],
    )?;
    pair.assert_hold(ITEM, &follow_up)?;
    assert_eq!(fs::read_dir(pair.item.dir.path().join("work"))?.count(), 2);
    Ok(())
}

#[test]
fn a_target_that_fits_two_sections_of_the_follow_up_is_refused(
) -> Result<(), TestError> {
    let follow_up = format!("{LATER}\n## Release\n\n### Acceptance Criteria\n");
    let pair = Pair::holding(ITEM, SIBLING, &follow_up)?;

    let output = pair
        .item
        .update(&move_to(SIBLING, &json!([at("searching", 2)])), &[])?;

    assert_reported(
        &output,
        1,
        &[
            "E_SECTION_AMBIGUOUS",
            "sections of work/0002-later.md",
            "\n    later/acceptance-criteria (line 8)\
             \n    later/release/acceptance-criteria (line 18)\n",
        ],
    )?;
    pair.assert_hold(ITEM, &follow_up)
}

#[test]
fn items_of_two_sections_move_together() -> Result<(), TestError> {
    let pair = Pair::holding(ITEM, SIBLING, LATER)?;

    let output = pair.item.update(
        &move_to(SIBLING, &json!([at("speed", 1), at("searching", 2)])),
        &[],
    )?;

    pair.assert_moved(
        &output,
        &without_the_second().replace("- Is fast\n", ""),
        &later_with_the_second()
            .replace("  matching items\n", "  matching items\n- Is fast\n"),
    )
}

#[test]
fn a_move_that_would_make_a_heading_names_it() -> Result<(), TestError> {
    let source = "## Search\n\nProse.\n- [ ] a\n---\n";
    let pair = Pair::holding(source, SIBLING, LATER)?;

    let output = pair
        .item
        .update(&move_to(SIBLING, &json!([at("search", 1)])), &[])?;

    assert_reported(
        &output,
        1,
        &[
            "E_CHECKLIST_ITEM_MISPLACED",
            "work/0001-search.md would have a new heading \"Prose.\"",
            "a blank line before a line such as `---`",
        ],
    )?;
    pair.assert_hold(source, LATER)
}

#[test]
fn the_words_of_acceptance_criteria_name_no_command_and_no_option(
) -> Result<(), TestError> {
    let item = Item::holding(ITEM)?;

    for arguments in [
        ["criteria", "work/0001-search.md"].as_slice(),
        &[
            "update",
            "work/0001-search.md",
            "--criteria",
            "request.json",
        ],
    ] {
        let output = item.work(arguments)?;

        item.assert_refused(&output, 2, &["error: un"])?;
    }
    Ok(())
}
