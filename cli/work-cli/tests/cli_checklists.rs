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
    let sections = listing.as_array().into_iter().flatten();
    sections.map(|section| section["section"].clone()).collect()
}

#[test]
fn lists_each_checklist_with_its_headings_and_items() -> Result<(), TestError> {
    assert_eq!(
        printed(MIXED_ITEM, &[])?,
        r#"[
  {"section":"acceptance-criteria","headings":["0001: Search","Acceptance Criteria"],"nested_boxes":0,"items":[
    {"box":"unticked","number":1,"section":"acceptance-criteria","text":"Searches by title"},
    {"box":"ticked","number":2,"section":"acceptance-criteria","text":"Lists the matching items"}
  ]},
  {"section":"searching","headings":["0001: Search","Acceptance Criteria","Searching"],"nested_boxes":1,"items":[
    {"box":null,"number":1,"section":"searching","text":"Is fast"},
    {"box":"unticked","number":2,"section":"searching","text":"Rebuilds within an hour"}
  ]},
  {"section":"listing","headings":["0001: Search","Acceptance Criteria","Listing"],"nested_boxes":1,"items":[
    {"box":null,"number":1,"section":"listing","text":"Sorts:"}
  ]},
  {"section":"before-we-ship","headings":["0001: Search","Before we ship"],"nested_boxes":0,"items":[
    {"box":"ticked","number":1,"section":"before-we-ship","text":"The changelog has an entry"}
  ]}
]
"#
    );
    Ok(())
}

#[test]
fn an_item_without_a_checklist_lists_none() -> Result<(), TestError> {
    for content in [
        "",
        "# An item\n\n## Acceptance Criteria\n\n- No box\n",
        "---\nid: \"0001\"\n---\n\nProse.\n",
    ] {
        assert_eq!(printed(content, &[])?, "[]\n", "{content:?}");
    }
    Ok(())
}

#[test]
fn one_section_is_listed_by_its_shortest_or_a_longer_reference(
) -> Result<(), TestError> {
    for reference in ["release/filter", "search/release/filter"] {
        assert_eq!(
            listed(TWO_FILTERS, &["--section", reference])?,
            json!([{
                "section": "release/filter",
                "headings": ["Search", "Release", "Filter"],
                "nested_boxes": 0,
                "items": [{
                    "box": "unticked",
                    "number": 1,
                    "section": "release/filter",
                    "text": "Works"
                }]
            }])
        );
    }
    Ok(())
}

#[test]
fn one_section_is_listed_also_without_a_box_or_an_item() -> Result<(), TestError>
{
    assert_eq!(
        listed(TWO_FILTERS, &["--section", "requirements/filter"])?,
        json!([{
            "section": "requirements/filter",
            "headings": ["Search", "Requirements", "Filter"],
            "nested_boxes": 0,
            "items": [{
                "box": null,
                "number": 1,
                "section": "requirements/filter",
                "text": "By title"
            }]
        }])
    );
    assert_eq!(
        listed(TWO_FILTERS, &["--section", "release"])?,
        json!([{
            "section": "release",
            "headings": ["Search", "Release"],
            "nested_boxes": 0,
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
fn a_reference_that_fits_several_sections_is_refused_with_each_in_full(
) -> Result<(), TestError> {
    for (content, reference, listed) in [
        (
            TWO_FILTERS,
            "filter",
            "\n    search/requirements/filter (line 5)\
             \n    search/release/filter (line 11)",
        ),
        (
            TWO_FILTERS,
            "Filter",
            "\n    search/requirements/filter (line 5)\
             \n    search/release/filter (line 11)",
        ),
        (
            "---\nid: 1\n---\n# Same\n\n- [ ] a\n\n# Same\n\n- [ ] b\n",
            "same",
            "\n    same (line 4)\n    same (line 8)",
        ),
        (
            "## Checks\n\n- [ ] a\n\n## Checks\n\n- [ ] b\n",
            "Checks",
            "\n    checks (line 1)\n    checks (line 5)",
        ),
        (
            "## Parity\n\n- [ ] a\n\n# Release\n\n## Parity\n\n- [ ] b\n",
            "parity",
            "\n    parity (line 1)\n    release/parity (line 7)",
        ),
    ] {
        assert_eq!(
            refused(content, &["--section", reference])?,
            format!(
                "Error: E_SECTION_AMBIGUOUS: '{reference}' fits several \
                 sections of 0001.md, because its heading stands there more \
                 than once:{listed}\nUse one that stands here once and is \
                 not the end of another. To name a section by any of the \
                 rest, one of those headings must be renamed first.\n"
            )
        );
    }
    Ok(())
}

#[test]
fn a_checklist_that_no_reference_names_is_listed_with_null(
) -> Result<(), TestError> {
    let unnamed = "- [ ] a\n\n# ???\n\n- [ ] b\n\n# Same\n\n- [ ] c\n\n\
                   # Same\n\n- [ ] d\n\n# Null\n\n- [ ] e\n";

    let listing = listed(unnamed, &[])?;

    assert_eq!(
        references(&listing),
        [
            Value::Null,
            Value::Null,
            Value::Null,
            Value::Null,
            json!("null")
        ]
    );
    assert_eq!(listing[0]["headings"], json!([]));
    assert_eq!(listing[0]["items"][0]["section"], Value::Null);
    assert_eq!(listing[4]["items"][0]["section"], json!("null"));
    assert_eq!(
        listed(unnamed, &["--section", "null"])?,
        json!([listing[4].clone()])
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

    assert_eq!(listing[0]["headings"], json!([r#"The "$HOME" of C:\new"#]));
    assert_eq!(listing[0]["section"], json!("the-home-of-c-new"));
    assert_eq!(listing[0]["items"][0]["text"], json!(text));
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
