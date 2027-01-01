//! Adapter/binary wiring for `work checklists list`, which lists the checklists of
//! a work item as JSON.

use std::path::Path;

use corpus::checklists::BoxState;
use corpus::checklists::ChecklistItem;
use corpus::checklists::HeadedSection;
use corpus::checklists::SectionCandidate;
use corpus::checklists::SectionProblem;
use corpus::checklists::SectionReader as _;
use corpus::checklists::SectionReference;
use corpus::checklists::UnreadableDocument;
use corpus_adapters::checklists::MarkdownSections;
use serde_json::json;

use crate::item_file::read;
use crate::refusal::Refusal;

/// The checklists of the work item at `path`, or its one section that
/// `reference` names, as a JSON array with one item to a line.
///
/// # Errors
///
/// A [`Refusal`] when the file cannot be read, or `reference` does not name
/// one section.
pub fn list(
    path: &Path,
    reference: Option<&SectionReference>,
) -> Result<String, Refusal> {
    let document = read(path)?;
    let sections = MarkdownSections
        .read(&document)
        .map_err(|problem| unreadable_document(path, problem))?;
    let listed: Vec<usize> = match reference {
        Some(reference) => {
            let index = sections.find(reference).map_err(|problem| {
                section_refusal(reference, &problem, path)
            })?;
            vec![index]
        }
        None => sections.checklists().map(|(index, _)| index).collect(),
    };
    let entries = listed.into_iter().filter_map(|index| {
        let section = sections.all().get(index)?;
        Some(as_json(section, sections.reference_of(index).as_ref()))
    });
    Ok(json_array(entries, ""))
}

pub fn unreadable_document(
    item: &Path,
    problem: UnreadableDocument,
) -> Refusal {
    let item = item.display();
    Refusal::from(match problem {
        UnreadableDocument::UnclosedFrontmatter => format!(
            "YAML frontmatter opened but not closed in {item}. Add a '---' \
             line after the last frontmatter key."
        ),
        UnreadableDocument::LoneCarriageReturn { line } => format!(
            "line {line} of {item} has a carriage return without a line \
             feed, so it is not clear where its lines end. Replace each of \
             these carriage returns with a line feed."
        ),
    })
}

pub fn section_refusal(
    reference: &SectionReference,
    problem: &SectionProblem,
    item: &Path,
) -> Refusal {
    match problem {
        SectionProblem::NotFound { known } => {
            section_not_found(reference, item, known)
        }
        SectionProblem::Ambiguous { candidates } => {
            section_ambiguous(reference, item, candidates)
        }
    }
}

fn section_not_found(
    reference: &SectionReference,
    item: &Path,
    known: &[SectionReference],
) -> Refusal {
    let meant = reference
        .in_kebab_case()
        .filter(|reference| known.contains(reference));
    let remedy = if known.is_empty() {
        ", and no heading that names one. Add a heading with that name."
            .to_owned()
    } else if let Some(meant) = meant {
        format!(
            ". Use '{meant}', which is how a reference to that heading is \
             written."
        )
    } else {
        format!(". Use one of the references it has:{}", indented(known))
    };
    Refusal::from(format!(
        "E_SECTION_NOT_FOUND: {} has no section '{reference}'{remedy}",
        item.display()
    ))
}

fn section_ambiguous(
    reference: &SectionReference,
    item: &Path,
    candidates: &[SectionCandidate],
) -> Refusal {
    let lines = candidates.iter().map(|candidate| {
        let SectionCandidate {
            heading,
            line,
            reference,
        } = candidate;
        let reference = reference
            .as_ref()
            .map_or_else(|| "no reference".to_owned(), ToString::to_string);
        format!("{reference}: '{heading}' on line {line}")
    });
    Refusal::from(format!(
        "E_SECTION_AMBIGUOUS: '{reference}' fits several sections of {}:{}\n\
         Use the reference of the one that is meant. To change one without a \
         reference, give its heading another name.",
        item.display(),
        indented(lines)
    ))
}

pub fn indented<Line: ToString>(
    lines: impl IntoIterator<Item = Line>,
) -> String {
    lines
        .into_iter()
        .flat_map(|line| ["\n    ".to_owned(), line.to_string()])
        .collect()
}

fn as_json(
    section: &HeadedSection,
    reference: Option<&SectionReference>,
) -> String {
    let reference = json!(reference.map(ToString::to_string));
    let headings = json!(section.headings);
    let items = section
        .items
        .iter()
        .enumerate()
        .map(|(index, item)| item_as_json(index + 1, item, &reference));
    format!(
        "{{\"section\":{reference},\"headings\":{headings},\
         \"nested_boxes\":{},\"items\":{}}}",
        section.nested_boxes(),
        json_array(items, "  ")
    )
}

fn item_as_json(
    number: usize,
    item: &ChecklistItem,
    section: &serde_json::Value,
) -> String {
    json!({
        "box": item.tick_box.map(|tick_box| box_name(tick_box.state)),
        "number": number,
        "section": section,
        "text": item.text,
    })
    .to_string()
}

fn json_array(
    entries: impl Iterator<Item = String>,
    indentation: &str,
) -> String {
    let lines: Vec<String> = entries
        .map(|entry| format!("\n{indentation}  {entry}"))
        .collect();
    if lines.is_empty() {
        return "[]".to_owned();
    }
    format!("[{}\n{indentation}]", lines.join(","))
}

const fn box_name(state: BoxState) -> &'static str {
    match state {
        BoxState::Ticked => "ticked",
        BoxState::Unticked => "unticked",
    }
}
