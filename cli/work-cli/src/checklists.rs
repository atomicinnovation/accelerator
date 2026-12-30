//! Adapter/binary wiring for `work checklists`, which lists the checklists of
//! a work item as JSON.

use std::path::Path;

use corpus::checklists::plain_text;
use corpus::checklists::BoxState;
use corpus::checklists::ChecklistItem;
use corpus::checklists::HeadedSection;
use corpus::checklists::SectionCandidate;
use corpus::checklists::SectionProblem;
use corpus::checklists::SectionReader as _;
use corpus::checklists::SectionReference;
use corpus::checklists::Sections;
use corpus::checklists::UnreadableDocument;
use corpus_adapters::checklists::MarkdownSections;
use serde_json::json;

use crate::exit_codes;
use crate::refusal::Refusal;

/// The checklists of the work item at `path`, or its one section that
/// `reference` names, as a JSON array with one item to a line.
///
/// # Errors
///
/// A [`Refusal`] when the file cannot be read, or `reference` does not name
/// one section.
pub fn list(path: &Path, reference: Option<&str>) -> Result<String, Refusal> {
    let document = contents_of(path)?;
    let sections = MarkdownSections
        .read(&document)
        .map_err(|problem| unreadable_document(path, problem))?;
    let listed: Vec<usize> = match reference {
        Some(reference) => {
            let index = find(&sections, reference).map_err(|problem| {
                section_refusal(&problem, reference, path, &document)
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

pub fn contents_of(path: &Path) -> Result<String, Refusal> {
    std::fs::read_to_string(path).map_err(|error| {
        failed(&format!("could not read {}: {error}", path.display()))
    })
}

pub fn unreadable_document(
    item: &Path,
    problem: UnreadableDocument,
) -> Refusal {
    let item = item.display();
    failed(&match problem {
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

pub fn failed(cause: &str) -> Refusal {
    Refusal {
        message: format!("Error: {cause}"),
        code: exit_codes::ERROR,
    }
}

fn find(sections: &Sections, reference: &str) -> Result<usize, SectionProblem> {
    reference
        .parse::<SectionReference>()
        .map_err(|_| SectionProblem::NotFound {
            known: sections.references(),
        })
        .and_then(|reference| sections.find(&reference))
}

fn section_refusal(
    problem: &SectionProblem,
    reference: &str,
    item: &Path,
    document: &str,
) -> Refusal {
    match problem {
        SectionProblem::NotFound { known } => {
            section_not_found(reference, item, known)
        }
        SectionProblem::Ambiguous { candidates } => {
            section_ambiguous(reference, item, document, candidates)
        }
    }
}

pub fn section_not_found(
    reference: &str,
    item: &Path,
    known: &[SectionReference],
) -> Refusal {
    let item = item.display();
    if known.is_empty() {
        return failed(&format!(
            "E_SECTION_NOT_FOUND: {item} has no section '{reference}', and \
             no heading that names one. Add a heading above the list."
        ));
    }
    failed(&format!(
        "E_SECTION_NOT_FOUND: {item} has no section '{reference}'. Use one \
         of the references it has:{}",
        indented(known)
    ))
}

/// `document` is the text of `item`, in which the lines are counted.
pub fn section_ambiguous(
    reference: &str,
    item: &Path,
    document: &str,
    candidates: &[SectionCandidate],
) -> Refusal {
    let lines = candidates.iter().map(|candidate| {
        let line = line_at(document, candidate.starts_at);
        format!("{} (line {line})", candidate.reference)
    });
    failed(&format!(
        "E_SECTION_AMBIGUOUS: '{reference}' fits several sections of {}:{}\n{}",
        item.display(),
        indented(lines),
        remedy_for(candidates)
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

fn line_at(document: &str, offset: usize) -> usize {
    document[..offset].matches('\n').count() + 1
}

fn remedy_for(candidates: &[SectionCandidate]) -> &'static str {
    let fits_alone = |candidate: &&SectionCandidate| {
        let fitted = candidates
            .iter()
            .filter(|other| candidate.reference.is_end_of(&other.reference));
        fitted.count() == 1
    };
    match candidates.iter().filter(fits_alone).count() {
        0 => {
            "None of these references fits one section only. Rename one of \
             the headings, or one above it."
        }
        usable if usable == candidates.len() => "Use one of these references.",
        _ => {
            "Use one that stands here once and is not the end of another. To \
             name a section by any of the rest, first rename its heading."
        }
    }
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
        "{{\"section\":{reference},\"headings\":{headings},\"items\":{}}}",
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
        "text": plain_text(&item.text),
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
