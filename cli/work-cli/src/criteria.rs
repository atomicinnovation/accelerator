//! Adapter/binary wiring for `work criteria`, which lists a work item's
//! acceptance criteria as JSON.

use std::path::Path;

use serde_json::json;
use work::criteria::BoxState;
use work::criteria::CriteriaReader as _;
use work::criteria::NumberedCriterion;
use work_adapters::criteria::MarkdownCriteria;

use crate::exit_codes;
use crate::refusal::Refusal;

/// The criteria of the item at `path`, as a JSON array with one criterion to
/// a line.
///
/// # Errors
///
/// A [`Refusal`] when the file cannot be read, its frontmatter never closes,
/// or it has no Acceptance Criteria section.
pub fn list(path: &Path) -> Result<String, Refusal> {
    let content = std::fs::read_to_string(path).map_err(|error| {
        failed(&format!("could not read {}: {error}", path.display()))
    })?;
    document::split(&content).map_err(|_| {
        failed(&format!(
            "YAML frontmatter opened but not closed in {}. Add a '---' line \
             after the last frontmatter key.",
            path.display()
        ))
    })?;
    let section = MarkdownCriteria
        .read(&content)
        .ok_or_else(|| section_missing(path))?;
    Ok(as_json(&section.numbered()))
}

fn failed(cause: &str) -> Refusal {
    Refusal {
        message: format!("Error: {cause}"),
        code: exit_codes::ERROR,
    }
}

fn section_missing(item: &Path) -> Refusal {
    failed(&format!(
        "E_CRITERIA_SECTION_MISSING: {} has no `## Acceptance Criteria` \
         section. Add the section to that item.",
        item.display()
    ))
}

fn as_json(criteria: &[NumberedCriterion]) -> String {
    if criteria.is_empty() {
        return "[]".to_owned();
    }
    let entries: Vec<String> = criteria
        .iter()
        .map(|criterion| {
            let entry = json!({
                "box": criterion.state.map(box_name),
                "number": criterion.number,
                "text": criterion.text,
            });
            format!("  {entry}")
        })
        .collect();
    format!("[\n{}\n]", entries.join(",\n"))
}

const fn box_name(state: BoxState) -> &'static str {
    match state {
        BoxState::Ticked => "ticked",
        BoxState::Unticked => "unticked",
    }
}
