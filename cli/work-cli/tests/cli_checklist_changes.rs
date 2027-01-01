//! CLI-boundary tests for `work checklists tick`, `untick` and `move`.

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

use serde_json::Value;

type TestError = Box<dyn std::error::Error>;

/// Frontmatter that would change if it were rendered.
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

const PATH: &str = "work/0001-search.md";

struct Item {
    dir: tempfile::TempDir,
    content: String,
}

impl Item {
    fn holding(content: &str) -> Result<Self, TestError> {
        let dir = tempfile::Builder::new()
            .prefix("work-cli-checklist-changes-")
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
        self.dir.path().join(PATH)
    }

    fn work(&self, args: &[&str]) -> Result<Output, TestError> {
        Ok(Command::new(env!("CARGO_BIN_EXE_accelerator-work"))
            .args(args)
            .current_dir(self.dir.path())
            .output()?)
    }

    fn tick(&self, items: &[&str]) -> Result<Output, TestError> {
        self.work(&[&["checklists", "tick", PATH], items].concat())
    }

    fn untick(&self, items: &[&str]) -> Result<Output, TestError> {
        self.work(&[&["checklists", "untick", PATH], items].concat())
    }

    fn move_to(
        &self,
        follow_up: &str,
        items: &[&str],
    ) -> Result<Output, TestError> {
        self.work(&move_of(PATH, follow_up, items))
    }

    fn listing(&self) -> Result<Value, TestError> {
        let output = self.work(&["checklists", "list", PATH])?;
        Ok(serde_json::from_slice(&output.stdout)?)
    }

    fn state(&self) -> Result<String, TestError> {
        let listing = self.listing()?;
        Ok(listing["state"].as_str().ok_or("no state")?.to_owned())
    }

    /// The reference and the box of each item that is listed.
    fn listed(&self) -> Result<Vec<(String, Value)>, TestError> {
        let listing = self.listing()?;
        let mut listed = Vec::new();
        for section in listing["checklists"].as_array().ok_or("no list")? {
            let name = section["section"].as_str().ok_or("no reference")?;
            for item in section["items"].as_array().ok_or("no items")? {
                let index = item["index"].as_str().ok_or("no index")?;
                listed.push((format!("{name}:{index}"), item["box"].clone()));
            }
        }
        Ok(listed)
    }

    fn assert_applied(
        &self,
        output: &Output,
        expected: &str,
    ) -> Result<(), TestError> {
        assert!(output.status.success(), "{output:?}");
        assert!(output.stderr.is_empty(), "{output:?}");
        assert_eq!(fs::read_to_string(self.path())?, expected);
        self.assert_state_printed(output)
    }

    fn assert_state_printed(&self, output: &Output) -> Result<(), TestError> {
        let printed = String::from_utf8(output.stdout.clone())?;
        assert_eq!(printed, format!("{}\n", self.state()?));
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

fn move_of<'a>(
    source: &'a str,
    follow_up: &'a str,
    items: &[&'a str],
) -> Vec<&'a str> {
    let target = ["--to", follow_up, "--section", "acceptance-criteria"];
    [&["checklists", "move", source], items, &target].concat()
}

fn first_ticked() -> String {
    ITEM.replace("[ ] Searches by title", "[x] Searches by title")
}

#[test]
fn a_tick_changes_one_byte_and_the_untick_restores_it() -> Result<(), TestError>
{
    let item = Item::holding(ITEM)?;

    item.assert_applied(&item.tick(&["searching:1"])?, &first_ticked())?;
    item.assert_applied(&item.untick(&["searching:1"])?, ITEM)
}

#[test]
fn every_listed_index_names_the_item_it_stands_beside() -> Result<(), TestError>
{
    let content = "# One\n\n- [ ] a\n  1. [ ] b\n     - [ ] c\n  2. d\n\n  \
                   between\n\n  - [ ] e\n- f\n  - [ ] g\n\n# Same\n\n- [ ] h\n\n\
                   # Same\n\n- [x] i\n- [ ] j\n";
    let item = Item::holding(content)?;
    let before = item.listed()?;

    for (place, (reference, tick_box)) in before.iter().enumerate() {
        if tick_box == "unticked" {
            let output = item.tick(&[reference])?;
            assert!(output.status.success(), "{output:?}");
            let mut expected = before.clone();
            expected[place].1 = "ticked".into();
            assert_eq!(item.listed()?, expected);
            fs::write(item.path(), content)?;
        }
    }
    assert_eq!(before.len(), 10);
    Ok(())
}

fn guarded<'a>(command: &[&'a str], state: &'a str) -> Vec<&'a str> {
    [command, &["--if-unchanged", state]].concat()
}

#[test]
fn three_changes_in_turn_are_each_guarded_by_the_code_before(
) -> Result<(), TestError> {
    let pair = Pair::holding(ITEM, SIBLING, LATER)?;
    let edited = LATER.replace("None.", "Edited since the listing.");
    fs::write(&pair.follow_up, &edited)?;
    let mut state = pair.item.state()?;

    for command in [
        vec!["checklists", "tick", PATH, "searching:1"],
        vec!["checklists", "untick", PATH, "searching:2"],
        move_of(PATH, SIBLING, &["searching:2"]),
    ] {
        let output = pair.item.work(&guarded(&command, &state))?;
        assert!(output.status.success(), "{output:?}");
        state = String::from_utf8(output.stdout)?.trim_end().to_owned();
    }

    assert_eq!(state, pair.item.state()?);
    pair.assert_hold(
        &without_the_second().replace("[ ] Searches by t", "[x] Searches by t"),
        &edited.replace(
            "the items\n",
            "the items\n- [ ] Lists the\n  matching items\n",
        ),
    )
}

#[test]
fn checklists_that_have_changed_are_refused_before_any_item_is_looked_up(
) -> Result<(), TestError> {
    let listed = Item::holding(ITEM)?.state()?;
    let source = ITEM.replace("- [ ] Agreed with the team\n", "- [x] Agreed\n");
    let pair = Pair::holding(&source, SIBLING, LATER)?;
    let move_first = move_of(PATH, SIBLING, &["searching:1"]);

    for command in [
        ["checklists", "tick", PATH, "searching:1"].as_slice(),
        &["checklists", "tick", PATH, "searching:2"],
        &["checklists", "untick", PATH, "gone:1"],
        &move_first,
    ] {
        let output = pair.item.work(&guarded(command, &listed))?;

        assert_reported(
            &output,
            4,
            &[
                "E_CHECKLISTS_CHANGED: the checklists of \
                 work/0001-search.md have changed",
                &format!("listed with the state '{listed}'"),
                "`accelerator work checklists list work/0001-search.md`",
            ],
        )?;
        pair.assert_hold(&source, LATER)?;
    }

    let unguarded = pair.item.tick(&["searching:1"])?;
    pair.assert_moved(
        &unguarded,
        &source.replace("[ ] Searches by title", "[x] Searches by title"),
        LATER,
    )
}

#[test]
fn a_change_outside_the_checklists_keeps_their_state() -> Result<(), TestError>
{
    let item = Item::holding(ITEM)?;
    let state = item.state()?;
    let edited = ITEM.replace("status: ready", "status: done");
    fs::write(item.path(), &edited)?;

    let output = item.tick(&["searching:1", "--if-unchanged", &state])?;

    item.assert_applied(
        &output,
        &edited.replace("[ ] Searches by title", "[x] Searches by title"),
    )
}

#[test]
fn a_nested_item_is_ticked_but_not_moved_by_itself() -> Result<(), TestError> {
    let pair = Pair::holding(ITEM, SIBLING, LATER)?;

    let moved = pair.item.move_to(SIBLING, &["speed:2", "speed:2.1"])?;
    assert_reported(&moved, 1, &["E_CHECKLIST_ITEM_NESTED", "Move `speed:2`"])?;
    pair.assert_hold(ITEM, LATER)?;
    let ticked = pair.item.tick(&["speed:2.1"])?;
    pair.assert_moved(&ticked, &ITEM.replace("[ ] nested", "[x] nested"), LATER)
}

#[test]
fn items_of_several_sections_are_ticked_together() -> Result<(), TestError> {
    let item = Item::holding(ITEM)?;

    let output = item.tick(&["speed:2", "searching:1", "summary:1"])?;

    item.assert_applied(
        &output,
        &first_ticked()
            .replace("[ ] Agreed", "[x] Agreed")
            .replace("[ ] Searches by author", "[x] Searches by author"),
    )
}

#[test]
fn a_malformed_reference_is_a_usage_error() -> Result<(), TestError> {
    let pair = Pair::holding(ITEM, SIBLING, LATER)?;
    for verb in ["tick", "untick", "move"] {
        for malformed in ["searching", "searching:", "searching:1.0", "a//b:1"]
        {
            let target: &[&str] = match verb {
                "move" => &["--to", SIBLING, "--section", "later"],
                _ => &[],
            };
            let named = ["checklists", verb, PATH, "searching:1", malformed];

            let output = pair.item.work(&[&named, target].concat())?;

            assert_reported(
                &output,
                2,
                &[
                    &format!("'{malformed}' for '<ITEM>...'"),
                    "expected `<section>:<index>`, as in \
                     `acceptance-criteria:3`",
                ],
            )?;
            pair.assert_hold(ITEM, LATER)?;
        }
    }
    for arguments in [
        ["list", PATH, "--section", "release/"].as_slice(),
        &[
            "move",
            PATH,
            "a:1",
            "--to",
            SIBLING,
            "--section",
            "release/",
        ],
    ] {
        let output = pair.item.work(&[&["checklists"], arguments].concat())?;

        assert_reported(
            &output,
            2,
            &[
                "'release/' for '--section <REFERENCE>'",
                "expected names without an empty one, as in `release/checks`",
            ],
        )?;
        pair.assert_hold(ITEM, LATER)?;
    }
    Ok(())
}

#[test]
fn a_change_without_an_item_or_a_target_is_a_usage_error(
) -> Result<(), TestError> {
    let item = Item::holding(ITEM)?;
    for arguments in [
        ["tick", PATH].as_slice(),
        &["untick", PATH],
        &["move", PATH, "--to", SIBLING, "--section", "later"],
        &["move", PATH, "searching:1", "--to", SIBLING],
        &["move", PATH, "searching:1", "--section", "later"],
    ] {
        let output = item.work(&[&["checklists"], arguments].concat())?;

        item.assert_refused(&output, 2, &["required arguments"])?;
    }
    Ok(())
}

#[test]
fn work_update_has_no_option_for_checklists() -> Result<(), TestError> {
    let item = Item::holding(ITEM)?;

    let output =
        item.work(&["update", PATH, "--checklists", "request.json"])?;
    item.assert_refused(&output, 2, &["unexpected argument '--checklists'"])?;
    let help = item.work(&["update", "--help"])?;
    assert!(!String::from_utf8(help.stdout)?.contains("checklist"));
    Ok(())
}

#[test]
fn one_item_that_is_refused_stops_every_other() -> Result<(), TestError> {
    let item = Item::holding(ITEM)?;

    let output = item.tick(&["searching:1", "searching:9"])?;

    item.assert_refused(&output, 1, &["E_CHECKLIST_ITEM_NOT_FOUND"])
}

#[test]
fn a_change_to_what_is_there_already_writes_nothing() -> Result<(), TestError> {
    let item = Item::holding(ITEM)?;
    let modified = fs::metadata(item.path())?.modified()?;

    item.assert_applied(&item.tick(&["searching:2"])?, ITEM)?;
    item.assert_applied(&item.untick(&["searching:1"])?, ITEM)?;

    assert_eq!(fs::metadata(item.path())?.modified()?, modified);
    Ok(())
}

#[test]
fn each_refusal_names_the_item_the_cause_and_the_remedy(
) -> Result<(), TestError> {
    for (named, parts) in [
        (
            "searching:9",
            [
                "E_CHECKLIST_ITEM_NOT_FOUND",
                "work/0001-search.md has no item `searching:9`",
                "`accelerator work checklists list work/0001-search.md`",
            ],
        ),
        (
            "speed:1",
            [
                "E_CHECKLIST_ITEM_NO_BOX",
                "\"speed:1 Is fast\"",
                "put `[ ]` after its list marker",
            ],
        ),
        (
            "notes:1",
            [
                "E_CHECKLIST_ITEM_NOT_FOUND",
                "has no item `notes:1`",
                "`accelerator work checklists list work/0001-search.md`",
            ],
        ),
    ] {
        let item = Item::holding(ITEM)?;

        let output = item.untick(&[named])?;

        item.assert_refused(
            &output,
            1,
            &[&parts[..], &["Error: E_", PATH]].concat(),
        )?;
    }
    Ok(())
}

#[test]
fn a_work_item_without_the_section_is_refused() -> Result<(), TestError> {
    let item = Item::holding("---\nid: \"0001\"\n---\n\n# An item\n")?;

    let output = item.tick(&["searching:1"])?;

    item.assert_refused(&output, 1, &["E_SECTION_NOT_FOUND", "0001-search.md"])
}

#[test]
fn frontmatter_that_never_closes_is_reported() -> Result<(), TestError> {
    let item = Item::holding(
        "---\nid: \"0001\"\n\n## Acceptance Criteria\n\n- [ ] a\n",
    )?;

    let output = item.tick(&["searching:1"])?;

    item.assert_refused(&output, 1, &["frontmatter opened but not closed"])
}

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
        self.assert_hold(source, follow_up)?;
        self.item.assert_state_printed(output)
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

        let output = pair.item.move_to(follow_up, &["searching:2"])?;

        pair.assert_moved(
            &output,
            &without_the_second(),
            &later_with_the_second(),
        )?;
    }
    Ok(())
}

#[test]
fn a_follow_up_is_the_same_item_however_its_path_is_spelt(
) -> Result<(), TestError> {
    let pair = Pair::holding(ITEM, SIBLING, LATER)?;
    let dir = pair.item.dir.path();
    std::os::unix::fs::symlink(dir.join("work"), dir.join("linked"))?;

    let through_a_link = pair
        .item
        .move_to("linked/0002-later.md", &["searching:2"])?;
    pair.assert_moved(
        &through_a_link,
        &without_the_second(),
        &later_with_the_second(),
    )?;

    let dotted = pair
        .item
        .move_to("./work/../work/0002-later.md", &["searching:1"])?;
    assert!(dotted.status.success(), "{dotted:?}");
    assert!(fs::read_to_string(&pair.follow_up)?
        .contains("- [ ] Searches by title\n"));
    Ok(())
}

#[test]
fn a_follow_up_can_be_a_bare_file_name() -> Result<(), TestError> {
    let pair = Pair::holding(ITEM, "0002-later.md", LATER)?;

    let output = pair.item.move_to("0002-later.md", &["searching:2"])?;

    pair.assert_moved(&output, &without_the_second(), &later_with_the_second())
}

#[test]
fn a_change_in_place_touches_no_other_file() -> Result<(), TestError> {
    let pair = Pair::holding(ITEM, SIBLING, LATER)?;
    let modified = fs::metadata(&pair.follow_up)?.modified()?;

    let output = pair.item.tick(&["searching:1"])?;

    pair.assert_moved(&output, &first_ticked(), LATER)?;
    assert_eq!(fs::metadata(&pair.follow_up)?.modified()?, modified);
    Ok(())
}

#[test]
fn a_refused_move_changes_neither_item() -> Result<(), TestError> {
    let holding = |item: &str| LATER.replace("- [ ] Exports the items\n", item);
    for (follow_up, moved, code, parts) in [
        (
            LATER.to_owned(),
            "searching:9",
            1,
            vec!["E_CHECKLIST_ITEM_NOT_FOUND", "no item `searching:9`"],
        ),
        (
            "---\nid: \"0002\"\n---\n\n# Later\n".to_owned(),
            "searching:2",
            1,
            vec!["E_SECTION_NOT_FOUND", "0002-later.md has no"],
        ),
        (
            holding("- [x] Lists the matching items\n"),
            "searching:2",
            4,
            vec![
                "E_CHECKLIST_ITEM_DUPLICATE",
                "0002-later.md already holds",
                "merge them by hand",
            ],
        ),
        (
            holding("```\nnever closed\n"),
            "searching:2",
            1,
            vec![
                "E_CHECKLIST_ITEM_MISPLACED",
                "'Acceptance Criteria' of work/0002-later.md",
            ],
        ),
        (
            "## Acceptance Criteria\n\n- [ ] a\n".to_owned(),
            "searching:2",
            1,
            vec![
                "E_FOLLOW_UP_NOT_FOUND",
                "0002-later.md has no frontmatter",
                "Name another",
            ],
        ),
    ] {
        let pair = Pair::holding(ITEM, SIBLING, &follow_up)?;

        let output = pair.item.move_to(SIBLING, &["searching:1", moved])?;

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

        let output = pair.item.move_to(SIBLING, &["searching:2"])?;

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
    let first_two = ["acceptance-criteria:1", "acceptance-criteria:2"];
    let to_later = move_of(PATH, SIBLING, &first_two);
    for (source, follow_up, command, named) in [
        (
            garbled,
            LATER,
            to_later.clone(),
            "line 6 of work/0001-search.md",
        ),
        (
            ITEM,
            garbled,
            move_of(PATH, SIBLING, &["searching:2"]),
            "line 6 of work/0002-later.md",
        ),
        (
            garbled,
            LATER,
            [&["checklists", "tick", PATH], &first_two[..]].concat(),
            "line 6 of work/0001-search.md",
        ),
    ] {
        let pair = Pair::holding(source, SIBLING, follow_up)?;

        let output = pair.item.work(&command)?;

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
fn a_section_out_of_place_is_named_and_both_files_are_kept(
) -> Result<(), TestError> {
    for (section, moved, named) in [
        (
            "- [ ] one\n\nProse.\n\n  - [x] indented\n",
            "acceptance-criteria:2",
            "section 'Acceptance Criteria' of work/0002-later.md",
        ),
        (
            "Prose.\n1. [ ] one\n2. [ ] two\n",
            "acceptance-criteria:1",
            "section 'Acceptance Criteria' of work/0001-search.md",
        ),
    ] {
        let source = format!("## Acceptance Criteria\n\n{section}");
        let pair = Pair::holding(&source, SIBLING, LATER)?;

        let output = pair.item.move_to(SIBLING, &[moved])?;

        assert_reported(&output, 1, &["E_CHECKLIST_ITEM_MISPLACED", named])?;
        pair.assert_hold(&source, LATER)?;
    }
    Ok(())
}

#[test]
fn two_items_with_one_text_are_moved_together() -> Result<(), TestError> {
    let twins = "- [ ] Same\n- [x] Same\n";
    let source = format!("## Acceptance Criteria\n\n{twins}- [ ] Other\n");
    let pair = Pair::holding(&source, SIBLING, LATER)?;

    let output = pair.item.move_to(
        SIBLING,
        &["acceptance-criteria:1", "acceptance-criteria:2"],
    )?;

    pair.assert_moved(
        &output,
        &source.replace(twins, ""),
        &LATER.replace("the items\n", &format!("the items\n{twins}")),
    )
}

#[test]
fn a_follow_up_that_is_no_file_is_refused_and_nothing_is_created(
) -> Result<(), TestError> {
    for absent in [DRAFT, "work"] {
        let item = Item::holding(ITEM)?;

        let output = item.move_to(absent, &["searching:2"])?;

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

    let output = pair.item.move_to(SIBLING, &["searching:2"])?;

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
        let output = item.move_to(same, &["searching:2"])?;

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

    let output = pair.item.move_to(SIBLING, &["searching:2"])?;

    assert_reported(&output, 1, &["could not read work/0001-search.md"])?;
    assert_eq!(fs::read_to_string(&pair.follow_up)?, LATER);
    Ok(())
}

#[test]
fn a_symbolic_link_to_an_item_is_refused_and_its_file_named(
) -> Result<(), TestError> {
    let tick = ["checklists", "tick", PATH, "searching:1"];
    let second = move_of(PATH, SIBLING, &["searching:2"]);
    let work = |dir: &Path, name: &str| dir.join("work").join(name);
    for (file, link, command) in [
        ("0001-search.md", "0001-real.md", tick.as_slice()),
        ("0001-search.md", "0001-real.md", &second),
        ("0002-later.md", "0002-real.md", &second),
    ] {
        let pair = Pair::holding(ITEM, SIBLING, LATER)?;
        let dir = pair.item.dir.path();
        let (named, real) = (work(dir, file), work(dir, link));
        fs::rename(&named, &real)?;
        std::os::unix::fs::symlink(link, &named)?;

        let output = pair.item.work(command)?;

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

    let output = item.work(&[
        "checklists",
        "tick",
        "linked/0001-search.md",
        "searching:1",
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

    let refused = pair.item.move_to(SIBLING, &["searching:2"])?;

    assert_reported(
        &refused,
        4,
        &[
            "E_CHECKLIST_ITEM_DUPLICATE",
            "delete each of them from section `acceptance-criteria` of \
             work/0002-later.md by its text, and run the move again",
        ],
    )?;
    pair.assert_hold(ITEM, &later_with_the_second())?;

    fs::write(&pair.follow_up, LATER)?;
    let moved = pair.item.move_to(SIBLING, &["searching:2"])?;

    pair.assert_moved(&moved, &without_the_second(), &later_with_the_second())
}

fn start(dir: &Path, command: &[&str]) -> Result<Child, TestError> {
    Ok(Command::new(env!("CARGO_BIN_EXE_accelerator-work"))
        .args(command)
        .current_dir(dir)
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()?)
}

/// The output of a command that reads `content` from a pipe in place of the
/// work item, and whether the item was locked when it was read. Reading a pipe
/// waits for its writer, which stops the command there.
fn run_on_a_pipe(
    item: &Item,
    command: &[&str],
    content: &str,
) -> Result<(Output, bool), TestError> {
    let path = item.path();
    fs::remove_file(&path)?;
    assert!(Command::new("mkfifo").arg(&path).status()?.success());
    let mut child = start(item.dir.path(), command)?;

    let pipe = path.clone();
    let writer = std::thread::spawn(move || {
        fs::OpenOptions::new().write(true).open(pipe)
    });
    wait_for(&mut child, || writer.is_finished())?;
    let is_locked = path.with_extension("md.lockdir").exists();
    let mut pipe = writer.join().map_err(|_| "the writer panicked")??;
    pipe.write_all(content.as_bytes())?;
    drop(pipe);
    Ok((child.wait_with_output()?, is_locked))
}

#[test]
fn a_work_item_is_locked_before_it_is_read_or_its_state_compared(
) -> Result<(), TestError> {
    let pair = Pair::holding(ITEM, SIBLING, LATER)?;
    let state = pair.item.state()?;
    let tick = ["checklists", "tick", PATH, "searching:1"];

    let (moved, is_locked) = run_on_a_pipe(
        &pair.item,
        &guarded(&move_of(PATH, SIBLING, &["searching:1"]), "another"),
        ITEM,
    )?;
    assert!(is_locked, "the source of a move was read without its lock");
    assert_reported(&moved, 4, &["E_CHECKLISTS_CHANGED"])?;

    let (ticked, is_locked) =
        run_on_a_pipe(&pair.item, &guarded(&tick, &state), ITEM)?;
    assert!(is_locked, "the work item was read without its lock");
    pair.item.assert_applied(&ticked, &first_ticked())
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
    let mut child = start(dir, &move_of(PATH, follow_up, &["searching:1"]))?;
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

    let first = ["acceptance-criteria:1"];
    let forth = start(dir, &move_of(PATH, SIBLING, &first))?;
    let back = start(dir, &move_of(SIBLING, PATH, &first))?;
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
fn a_section_that_a_reference_does_not_name_alone_is_refused(
) -> Result<(), TestError> {
    let item = Item::holding(
        "# Search\n\n## One\n\n### Notes\n\n- [ ] a\n\n## Two\n\n### Notes\n",
    )?;

    let ambiguous = item.tick(&["notes:1"])?;
    item.assert_refused(
        &ambiguous,
        1,
        &[
            "E_SECTION_AMBIGUOUS: 'notes' fits several sections of \
             work/0001-search.md",
            "\n    one/notes: 'Notes' on line 5\n    two/notes: 'Notes' on line \
             11\n",
        ],
    )?;
    let missing = item.tick(&["three:1"])?;
    item.assert_refused(
        &missing,
        1,
        &[
            "E_SECTION_NOT_FOUND: work/0001-search.md has no section 'three'",
            "\n    search\n    one\n    one/notes\n    two\n    two/notes\n",
        ],
    )?;

    let full = item.tick(&["search/one/notes:1"])?;
    item.assert_applied(&full, &item.content.replace("[ ]", "[x]"))
}

#[test]
fn a_section_whose_heading_is_null_is_named_by_that_text(
) -> Result<(), TestError> {
    let content = "# Null\n\n- [ ] a\n";
    let item = Item::holding(content)?;

    let output = item.tick(&["null:1"])?;

    item.assert_applied(&output, &content.replace("[ ]", "[x]"))
}

#[test]
fn a_target_that_the_follow_up_does_not_have_is_not_created(
) -> Result<(), TestError> {
    let follow_up = LATER.replace("## Acceptance Criteria", "## Parity");
    let pair = Pair::holding(ITEM, SIBLING, &follow_up)?;

    let output = pair.item.move_to(SIBLING, &["searching:2"])?;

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

    let output = pair.item.move_to(SIBLING, &["searching:2"])?;

    assert_reported(
        &output,
        1,
        &[
            "E_SECTION_AMBIGUOUS",
            "sections of work/0002-later.md",
            "\n    later/acceptance-criteria: 'Acceptance Criteria' on line 8\
             \n    release/acceptance-criteria: 'Acceptance Criteria' on line \
             18\n",
        ],
    )?;
    pair.assert_hold(ITEM, &follow_up)
}
