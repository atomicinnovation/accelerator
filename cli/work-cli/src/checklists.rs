//! Adapter/binary wiring for `work checklists list`, which lists the checklists of
//! a work item as JSON.

use std::path::Path;

use corpus::checklists::BoxState;
use corpus::checklists::ChecklistItem;
use corpus::checklists::ItemIndex;
use corpus::checklists::SectionCandidate;
use corpus::checklists::SectionProblem;
use corpus::checklists::SectionReader as _;
use corpus::checklists::SectionReference;
use corpus::checklists::Sections;
use corpus::checklists::UnreadableDocument;
use corpus_adapters::checklists::MarkdownSections;
use serde_json::json;
use sha2::Digest as _;
use sha2::Sha256;

use crate::item_file::read;
use crate::refusal::Refusal;

/// The checklists of the work item at `path`, or its one section that
/// `reference` names, as a JSON object with one item to a line, and the code
/// of the state that all of them have.
///
/// # Errors
///
/// A [`Refusal`] when the file cannot be read, or `reference` does not name
/// one section.
pub fn list(
    path: &Path,
    reference: Option<&SectionReference>,
) -> Result<String, Refusal> {
    let sections = sections_of(&read(path)?, path)?;
    let listed: Vec<usize> = match reference {
        Some(reference) => {
            let index = sections.find(reference).map_err(|problem| {
                section_refusal(reference, &problem, path)
            })?;
            vec![index]
        }
        None => sections.checklists().map(|(index, _)| index).collect(),
    };
    let entries = listed.into_iter().map(|index| entry(&sections, index));
    Ok(format!(
        r#"{{"state": "{}", "checklists": {}}}"#,
        state_of(&sections),
        json_array(entries, "")
    ))
}

/// The code of the state that the checklists in `document` have.
pub fn state_code(document: &str, path: &Path) -> Result<String, Refusal> {
    Ok(state_of(&sections_of(document, path)?))
}

/// The same as long as every reference and every item is.
fn state_of(sections: &Sections) -> String {
    let entries: String = (0..sections.all().len())
        .map(|index| entry(sections, index))
        .collect();
    let digest: [u8; 32] = Sha256::digest(entries).into();
    let [first, second, third, fourth, ..] = digest;
    format!("{:08x}", u32::from_be_bytes([first, second, third, fourth]))
}

fn sections_of(document: &str, path: &Path) -> Result<Sections, Refusal> {
    MarkdownSections
        .read(document)
        .map_err(|problem| unreadable_document(path, problem))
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

fn entry(sections: &Sections, index: usize) -> String {
    let section = &sections.all()[index];
    let reference = sections.reference_of(index);
    let mut items = Vec::new();
    list_items(&section.items, &[], &mut items);
    format!(
        r#"{{"section": {}, "headings": {}, "items": {}}}"#,
        json!(reference.map(|reference| reference.to_string())),
        json!(section.headings),
        json_array(items.into_iter(), "  ")
    )
}

/// Each item before those nested in it.
fn list_items(
    items: &[ChecklistItem],
    around: &[usize],
    listed: &mut Vec<String>,
) {
    for (at, item) in items.iter().enumerate() {
        let index = ItemIndex([around, &[at + 1]].concat());
        listed.push(format!(
            r#"{{"index": "{index}", "box": {}, "text": {}}}"#,
            json!(item.tick_box.map(|tick_box| box_name(tick_box.state))),
            json!(item.text)
        ));
        list_items(&item.nested, &index.0, listed);
    }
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
