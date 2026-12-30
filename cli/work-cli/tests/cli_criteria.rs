//! CLI-boundary tests for `work criteria`.

use std::fs;
use std::path::Path;
use std::process::Command;
use std::process::Output;

use serde_json::json;
use serde_json::Value;

type TestError = Box<dyn std::error::Error>;

const MIXED_ITEM: &str = "---\nid: \"0001\"\n---\n\n## Acceptance Criteria\n\
     \n### Searching\n\n- [ ] Searches by title\n- [x] Lists the\n  \
     matching items\n\n```\n- [ ] example\n```\n\n### Speed\n\n- Is fast\n\
     - [ ] Rebuilds within\n  an hour\n  - [ ] nested\n\n## Next\n\n- no\n";

fn criteria(dir: &Path, path: &str) -> Result<Output, TestError> {
    Ok(Command::new(env!("CARGO_BIN_EXE_accelerator-work"))
        .args(["criteria", path])
        .current_dir(dir)
        .output()?)
}

fn listed(content: &str) -> Result<Value, TestError> {
    let dir = tempfile::tempdir()?;
    fs::write(dir.path().join("0001.md"), content)?;
    let output = criteria(dir.path(), "0001.md")?;
    assert!(output.status.success(), "{output:?}");
    Ok(serde_json::from_slice(&output.stdout)?)
}

fn refused(content: &str) -> Result<String, TestError> {
    let dir = tempfile::tempdir()?;
    fs::write(dir.path().join("0001.md"), content)?;
    let output = criteria(dir.path(), "0001.md")?;
    assert_eq!(output.status.code(), Some(1), "{output:?}");
    assert!(output.stdout.is_empty(), "{output:?}");
    Ok(String::from_utf8(output.stderr)?)
}

#[test]
fn lists_each_criterion_with_its_number_text_and_box() -> Result<(), TestError>
{
    assert_eq!(
        listed(MIXED_ITEM)?,
        json!([
            {"number": 1, "text": "Searches by title", "box": "unticked"},
            {
                "number": 2,
                "text": "Lists the matching items",
                "box": "ticked"
            },
            {"number": 3, "text": "Is fast", "box": null},
            {
                "number": 4,
                "text": "Rebuilds within an hour",
                "box": "unticked"
            },
        ])
    );
    Ok(())
}

#[test]
fn a_text_survives_json_whatever_it_holds() -> Result<(), TestError> {
    let text = r#"Given `a`, when "b" or 'c', then $(d) \_ costs $5 — é"#;

    assert_eq!(
        listed(&format!("## Acceptance Criteria\n\n- [ ] {text}\n"))?,
        json!([{"number": 1, "text": text, "box": "unticked"}])
    );
    Ok(())
}

#[test]
fn a_section_without_criteria_lists_none() -> Result<(), TestError> {
    assert_eq!(
        listed("## Acceptance Criteria\n\nTo be agreed.\n")?,
        json!([])
    );
    Ok(())
}

#[test]
fn an_item_without_the_section_is_refused_with_its_remedy(
) -> Result<(), TestError> {
    let message = refused("---\nid: \"0001\"\n---\n\n# An item\n")?;

    assert!(
        message.starts_with("Error: E_CRITERIA_SECTION_MISSING: 0001.md"),
        "{message}"
    );
    assert!(message.contains("Add the section"), "{message}");
    Ok(())
}

#[test]
fn frontmatter_that_never_closes_is_reported_before_the_section(
) -> Result<(), TestError> {
    let message =
        refused("---\nid: \"0001\"\n\n## Acceptance Criteria\n\n- [ ] a\n")?;

    assert!(
        message.contains("frontmatter opened but not closed in 0001.md"),
        "{message}"
    );
    Ok(())
}

#[test]
fn a_missing_file_is_named() -> Result<(), TestError> {
    let dir = tempfile::tempdir()?;

    let output = criteria(dir.path(), "0009.md")?;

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

    let output = criteria(dir.path(), "0001.md")?;

    assert!(output.status.success(), "{output:?}");
    assert_eq!(fs::read_to_string(&path)?, MIXED_ITEM);
    assert_eq!((modified(&path)?, modified(dir.path())?), before);
    assert_eq!(fs::read_dir(dir.path())?.count(), 1);
    Ok(())
}
