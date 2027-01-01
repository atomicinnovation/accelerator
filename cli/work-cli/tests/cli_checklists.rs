//! CLI-boundary tests for `work checklists list`.

use std::fs;
use std::path::Path;
use std::process::Command;
use std::process::Output;

use serde_json::json;
use serde_json::Value;

type TestError = Box<dyn std::error::Error>;

const MIXED_ITEM: &str = "\
---
id: \"0001\"
---

# 0001: Search

## Acceptance Criteria

- [ ] Searches by title
- [x] Lists the
  matching items

```
- [ ] example
```

> - [ ] example

### Searching

- Is fast
- [ ] Rebuilds within
  an hour
  - [x] nested

### Listing

- Sorts:
  - [ ] by title
    - [x] in both directions
  - [ ] by author

## Background

- No box here

## Before we ship

1. [X] The changelog has an entry
";

const TWO_FILTERS: &str = "\
# Search

## Requirements

### Filter

- By title

## Release

### Filter

- [ ] Works
";

fn run(dir: &Path, args: &[&str]) -> Result<Output, TestError> {
    Ok(Command::new(env!("CARGO_BIN_EXE_accelerator-work"))
        .args(["checklists", "list"])
        .args(args)
        .current_dir(dir)
        .output()?)
}

fn run_on(content: &str, options: &[&str]) -> Result<Output, TestError> {
    let dir = tempfile::tempdir()?;
    fs::write(dir.path().join("0001.md"), content)?;
    run(dir.path(), &[&["0001.md"], options].concat())
}

fn printed(content: &str, options: &[&str]) -> Result<String, TestError> {
    let output = run_on(content, options)?;
    assert!(output.status.success(), "{output:?}");
    assert!(output.stderr.is_empty(), "{output:?}");
    Ok(String::from_utf8(output.stdout)?)
}

fn listed(content: &str, options: &[&str]) -> Result<Value, TestError> {
    Ok(serde_json::from_str(&printed(content, options)?)?)
}

fn refused(content: &str, options: &[&str]) -> Result<String, TestError> {
    let output = run_on(content, options)?;
    assert_eq!(output.status.code(), Some(1), "{output:?}");
    assert!(output.stdout.is_empty(), "{output:?}");
    Ok(String::from_utf8(output.stderr)?)
}

fn references(listing: &Value) -> Vec<Value> {
    let sections = listing["checklists"].as_array().into_iter().flatten();
    sections.map(|section| section["section"].clone()).collect()
}

#[test]
fn lists_each_checklist_with_its_headings_and_items() -> Result<(), TestError> {
    let listing = printed(MIXED_ITEM, &[])?;

    let (state, checklists) = listing
        .strip_prefix(r#"{"state": ""#)
        .and_then(|rest| rest.split_at_checked(8))
        .ok_or("no state")?;
    assert!(
        state.chars().all(|digit| digit.is_ascii_hexdigit()),
        "{state}"
    );
    assert_eq!(
        checklists,
        r#"", "checklists": [
  {"section": "acceptance-criteria", "headings": ["0001: Search","Acceptance Criteria"], "items": [
    {"index": "1", "box": "unticked", "text": "Searches by title"},
    {"index": "2", "box": "ticked", "text": "Lists the matching items"}
  ]},
  {"section": "searching", "headings": ["0001: Search","Acceptance Criteria","Searching"], "items": [
    {"index": "1", "box": null, "text": "Is fast"},
    {"index": "2", "box": "unticked", "text": "Rebuilds within an hour"},
    {"index": "2.1", "box": "ticked", "text": "nested"}
  ]},
  {"section": "listing", "headings": ["0001: Search","Acceptance Criteria","Listing"], "items": [
    {"index": "1", "box": null, "text": "Sorts:"},
    {"index": "1.1", "box": "unticked", "text": "by title"},
    {"index": "1.1.1", "box": "ticked", "text": "in both directions"},
    {"index": "1.2", "box": "unticked", "text": "by author"}
  ]},
  {"section": "before-we-ship", "headings": ["0001: Search","Before we ship"], "items": [
    {"index": "1", "box": "ticked", "text": "The changelog has an entry"}
  ]}
]}
"#
    );
    Ok(())
}

fn edited(edit: &(&str, &str)) -> String {
    let (before, after) = edit;
    assert_eq!(MIXED_ITEM.matches(before).count(), 1, "{before:?}");
    MIXED_ITEM.replace(before, after)
}

#[test]
fn the_state_is_another_after_any_change_that_a_reference_or_an_item_shows(
) -> Result<(), TestError> {
    let before = listed(MIXED_ITEM, &[])?["state"].clone();
    for edit in [
        ("- [ ] Searches by title\n", ""),
        ("- [ ] Searches by title\n", "- [ ] Added\n- [ ] Searches by title\n"),
        ("Searches by title", "Searches by name"),
        ("[ ] Searches by title", "[x] Searches by title"),
        ("[ ] Searches by title", "Searches by title"),
        ("  - [x] nested\n", ""),
        ("    - [x] in both directions\n", "  - [x] in both directions\n"),
        (
            "  - [ ] by title\n    - [x] in both directions\n  - [ ] by author\n",
            "  - [ ] by author\n  - [ ] by title\n    - [x] in both directions\n",
        ),
        ("- No box here\n", "- Another\n- No box here\n"),
        ("## Background\n", "## History\n"),
        ("## Background\n", "### Background\n"),
        ("## Background\n", ""),
        ("## Background\n", "## Empty\n\n## Background\n"),
        ("### Listing\n", "## Listing\n"),
    ] {
        assert_ne!(listed(&edited(&edit), &[])?["state"], before, "{edit:?}");
    }
    Ok(())
}

#[test]
fn the_state_is_another_when_two_sections_of_one_name_exchange_their_items(
) -> Result<(), TestError> {
    let checks = |first: &str, second: &str| {
        format!("# Checks\n\n- [ ] {first}\n\n# Checks\n\n- [ ] {second}\n")
    };

    let before = listed(&checks("a", "b"), &[])?;
    let after = listed(&checks("b", "a"), &[])?;

    assert_eq!(references(&before), references(&after));
    assert_ne!(before["state"], after["state"]);
    Ok(())
}

#[test]
fn the_state_is_the_same_after_any_other_change() -> Result<(), TestError> {
    let before = listed(MIXED_ITEM, &[])?["state"].clone();
    for edit in [
        ("id: \"0001\"", "id: \"0001\"\nstatus: done"),
        ("## Background\n", "## Background\n\nProse.\n"),
        ("## Background\n", "\n\n## Background\n"),
        ("Lists the\n  matching", "Lists\n  the matching"),
        ("[X] The", "[x] The"),
    ] {
        assert_eq!(listed(&edited(&edit), &[])?["state"], before, "{edit:?}");
    }
    let one = listed(MIXED_ITEM, &["--section", "background"])?;
    assert_eq!(one["state"], before);
    Ok(())
}

#[test]
fn an_item_without_a_checklist_lists_none() -> Result<(), TestError> {
    for content in [
        "",
        "# An item\n\n## Acceptance Criteria\n\n- No box\n",
        "---\nid: \"0001\"\n---\n\nProse.\n",
    ] {
        assert_eq!(
            listed(content, &[])?["checklists"],
            json!([]),
            "{content:?}"
        );
    }
    Ok(())
}

#[test]
fn one_section_is_listed_by_its_shortest_or_a_longer_reference(
) -> Result<(), TestError> {
    for reference in ["release/filter", "search/release/filter"] {
        assert_eq!(
            listed(TWO_FILTERS, &["--section", reference])?["checklists"],
            json!([{
                "section": "release/filter",
                "headings": ["Search", "Release", "Filter"],
                "items": [{"index": "1", "box": "unticked", "text": "Works"}]
            }])
        );
    }
    Ok(())
}

#[test]
fn one_section_is_listed_also_without_a_box_or_an_item() -> Result<(), TestError>
{
    assert_eq!(
        listed(TWO_FILTERS, &["--section", "requirements/filter"])?
            ["checklists"],
        json!([{
            "section": "requirements/filter",
            "headings": ["Search", "Requirements", "Filter"],
            "items": [{"index": "1", "box": null, "text": "By title"}]
        }])
    );
    assert_eq!(
        listed(TWO_FILTERS, &["--section", "release"])?["checklists"],
        json!([{
            "section": "release",
            "headings": ["Search", "Release"],
            "items": []
        }])
    );
    Ok(())
}

#[test]
fn a_section_that_is_not_there_is_met_with_the_references_that_are(
) -> Result<(), TestError> {
    for reference in ["filters", "null"] {
        assert_eq!(
            refused(TWO_FILTERS, &["--section", reference])?,
            format!(
                "Error: E_SECTION_NOT_FOUND: 0001.md has no section \
                 '{reference}'. Use one of the references it has:\n    \
                 search\n    requirements\n    requirements/filter\n    \
                 release\n    release/filter\n"
            )
        );
    }
    Ok(())
}

#[test]
fn a_section_given_by_its_heading_is_met_with_its_reference(
) -> Result<(), TestError> {
    assert_eq!(
        refused(TWO_FILTERS, &["--section", "Release/Filter"])?,
        "Error: E_SECTION_NOT_FOUND: 0001.md has no section \
         'Release/Filter'. Use 'release/filter', which is how a reference to \
         that heading is written.\n"
    );
    Ok(())
}

#[test]
fn a_document_that_names_no_section_says_that_a_heading_is_missing(
) -> Result<(), TestError> {
    assert_eq!(
        refused("- [ ] one\n", &["--section", "release"])?,
        "Error: E_SECTION_NOT_FOUND: 0001.md has no section 'release', and \
         no heading that names one. Add a heading with that name.\n"
    );
    Ok(())
}

#[test]
fn a_reference_that_fits_several_sections_is_refused_with_the_one_of_each(
) -> Result<(), TestError> {
    let filters = "\n    requirements/filter: 'Filter' on line 5\
                   \n    release/filter: 'Filter' on line 11";
    for (content, reference, listed) in [
        (TWO_FILTERS, "filter", filters),
        (TWO_FILTERS, "Filter", filters),
        (
            "---\nid: 1\n---\n# Same\n\n- [ ] a\n\n# Same\n\n- [ ] b\n",
            "Same",
            "\n    same/1: 'Same' on line 4\n    same/2: 'Same' on line 8",
        ),
        (
            "# Checks\n\n## 1\n\n- [ ] a\n\n# Checks\n",
            "checks/1",
            "\n    no reference: 'Checks' on line 1\n    1: '1' on line 3",
        ),
    ] {
        assert_eq!(
            refused(content, &["--section", reference])?,
            format!(
                "Error: E_SECTION_AMBIGUOUS: '{reference}' fits several \
                 sections of 0001.md:{listed}\nUse the reference of the one \
                 that is meant. To change one without a reference, give its \
                 heading another name.\n"
            )
        );
    }
    Ok(())
}

#[test]
fn a_checklist_that_no_reference_names_is_listed_with_null(
) -> Result<(), TestError> {
    let unnamed = "- [ ] a\n\n# ???\n\n- [ ] b\n\n# Same\n\n- [ ] c\n\n\
                   ## 1\n\n- [ ] d\n\n# Same\n\n- [ ] e\n\n# Null\n\n\
                   - [ ] f\n";

    let listing = listed(unnamed, &[])?;

    assert_eq!(
        references(&listing),
        [
            Value::Null,
            Value::Null,
            Value::Null,
            json!("1"),
            json!("same/2"),
            json!("null")
        ]
    );
    assert_eq!(listing["checklists"][0]["headings"], json!([]));
    assert_eq!(
        listed(unnamed, &["--section", "null"])?["checklists"],
        json!([listing["checklists"][5].clone()])
    );
    Ok(())
}

#[test]
fn texts_and_headings_survive_json_whatever_they_hold() -> Result<(), TestError>
{
    let text = r#"Given `a`, when "b" or 'c', then $(d) \_ costs $5 — é"#;

    let listing = listed(
        &format!("## The \"$HOME\" of `C:\\new`\n\n- [ ] {text}\n"),
        &[],
    )?;

    assert_eq!(
        listing["checklists"][0]["headings"],
        json!([r#"The "$HOME" of C:\new"#])
    );
    assert_eq!(
        listing["checklists"][0]["section"],
        json!("the-home-of-c-new")
    );
    assert_eq!(listing["checklists"][0]["items"][0]["text"], json!(text));
    Ok(())
}

#[test]
fn frontmatter_that_never_closes_is_reported() -> Result<(), TestError> {
    let message = refused("---\nid: \"0001\"\n\n## One\n\n- [ ] a\n", &[])?;

    assert!(
        message.contains("frontmatter opened but not closed in 0001.md"),
        "{message}"
    );
    Ok(())
}

#[test]
fn a_carriage_return_that_ends_a_line_alone_is_reported(
) -> Result<(), TestError> {
    assert_eq!(
        refused("# One\n\n- [ ] a\r- [ ] b\n", &[])?,
        "Error: line 3 of 0001.md has a carriage return without a line feed, \
         so it is not clear where its lines end. Replace each of these \
         carriage returns with a line feed.\n"
    );
    Ok(())
}

#[test]
fn a_missing_file_is_named() -> Result<(), TestError> {
    let dir = tempfile::tempdir()?;

    let output = run(dir.path(), &["0009.md"])?;

    assert_eq!(output.status.code(), Some(1));
    let message = String::from_utf8(output.stderr)?;
    assert!(message.contains("could not read 0009.md"), "{message}");
    Ok(())
}

#[test]
fn listing_changes_neither_the_file_nor_its_directory() -> Result<(), TestError>
{
    let dir = tempfile::tempdir()?;
    let path = dir.path().join("0001.md");
    fs::write(&path, MIXED_ITEM)?;
    let modified = |path: &Path| fs::metadata(path)?.modified();
    let before = (modified(&path)?, modified(dir.path())?);

    let output = run(dir.path(), &["0001.md"])?;

    assert!(output.status.success(), "{output:?}");
    assert_eq!(fs::read_to_string(&path)?, MIXED_ITEM);
    assert_eq!((modified(&path)?, modified(dir.path())?), before);
    assert_eq!(fs::read_dir(dir.path())?.count(), 1);
    Ok(())
}
