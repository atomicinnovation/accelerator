//! The checklists of a document under `meta/`: its sections, how one is
//! named, and the check boxes in it.

use std::fmt;
use std::ops::Range;
use std::str::FromStr;

const APOSTROPHES: [char; 2] = ['\'', '’'];
const COMBINING_ACCENTS: std::ops::RangeInclusive<char> = '\u{300}'..='\u{36f}';

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum BoxState {
    Ticked,
    Unticked,
}

/// `state_offset` is the place of the mark, which is one byte.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct TickBox {
    pub state: BoxState,
    pub state_offset: usize,
}

/// `text` is a [`plain_text`]. `span` leaves out the blank lines that follow.
/// It covers whole lines, but for a nested item, where it has no white space at
/// either end.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ChecklistItem {
    pub text: String,
    pub tick_box: Option<TickBox>,
    /// The items directly inside it.
    pub nested: Vec<Self>,
    pub span: Range<usize>,
}

/// The form in which texts are shown and compared: every run of spaces, tabs
/// and line breaks is one space, with none at the ends. A non-breaking space
/// is part of the text.
#[must_use]
pub fn plain_text(text: &str) -> String {
    text.split([' ', '\t', '\r', '\n'])
        .filter(|word| !word.is_empty())
        .collect::<Vec<_>>()
        .join(" ")
}

/// The length of `text` up to the blank lines that end it.
#[must_use]
pub fn length_without_blank_end(text: &str) -> usize {
    let blank_end: usize = text
        .split_inclusive('\n')
        .rev()
        .take_while(|line| line.trim_ascii().is_empty())
        .map(str::len)
        .sum();
    text.len() - blank_end
}

/// How many of `items` have a box, those nested in them included.
fn boxes_in(items: &[ChecklistItem]) -> usize {
    items
        .iter()
        .map(|item| {
            usize::from(item.tick_box.is_some()) + boxes_in(&item.nested)
        })
        .sum()
}

/// A heading and the text below it up to the next one, or the text above the
/// first heading, which has no `headings`.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct HeadedSection {
    /// From the outermost to its own.
    pub headings: Vec<String>,
    pub span: Range<usize>,
    /// The number of its first line in the file.
    pub line: usize,
    pub items: Vec<ChecklistItem>,
}

impl HeadedSection {
    #[must_use]
    pub fn nested_boxes(&self) -> usize {
        self.items.iter().map(|item| boxes_in(&item.nested)).sum()
    }

    /// Whether any list of the section holds a box, nested lists included.
    #[must_use]
    pub fn holds_a_box(&self) -> bool {
        boxes_in(&self.items) > 0
    }

    /// `None` when its own heading has no name.
    fn full_reference(&self) -> Option<SectionReference> {
        name_of(self.headings.last()?)?;
        let names = self.headings.iter().filter_map(|text| name_of(text));
        Some(SectionReference(names.collect()))
    }
}

/// A heading in kebab case. `None` when it holds no letter and no digit.
fn name_of(heading: &str) -> Option<String> {
    let kept = heading.to_lowercase().replace(APOSTROPHES, "");
    let name = kept
        .split(|character| !stays_in_a_name(character))
        .filter(|word| !word.is_empty())
        .collect::<Vec<_>>()
        .join("-");
    name.contains(char::is_alphanumeric).then_some(name)
}

fn stays_in_a_name(character: char) -> bool {
    character.is_alphanumeric() || COMBINING_ACCENTS.contains(&character)
}

/// The names of a section's heading and of as many of those above it as are
/// given, outermost first. Written with a `/` between them.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct SectionReference(Vec<String>);

impl SectionReference {
    /// What it is when its parts are the texts of headings. `None` when one of
    /// them has no name.
    #[must_use]
    pub fn in_kebab_case(&self) -> Option<Self> {
        let names: Option<_> =
            self.0.iter().map(|heading| name_of(heading)).collect();
        names.map(Self)
    }

    fn ends(&self) -> impl Iterator<Item = Self> + '_ {
        (0..self.0.len())
            .rev()
            .map(|start| Self(self.0[start..].to_vec()))
    }
}

impl fmt::Display for SectionReference {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str(&self.0.join("/"))
    }
}

/// A text of another shape than the reference that it is read as.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct MalformedReference {
    expected: &'static str,
}

const SECTION_SHAPE: MalformedReference = MalformedReference {
    expected: "names without an empty one, as in `release/checks`",
};

const ITEM_SHAPE: MalformedReference = MalformedReference {
    expected: "`<section>:<index>`, as in `acceptance-criteria:3`",
};

impl fmt::Display for MalformedReference {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "expected {}", self.expected)
    }
}

impl std::error::Error for MalformedReference {}

impl FromStr for SectionReference {
    type Err = MalformedReference;

    fn from_str(text: &str) -> Result<Self, Self::Err> {
        let names: Vec<String> = text.split('/').map(str::to_owned).collect();
        if names.iter().any(String::is_empty) {
            return Err(SECTION_SHAPE);
        }
        Ok(Self(names))
    }
}

/// An item by its section and its number there, which counts from 1. Written
/// with a `:` between them.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ItemReference {
    pub section: SectionReference,
    pub number: usize,
}

impl fmt::Display for ItemReference {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{}:{}", self.section, self.number)
    }
}

impl FromStr for ItemReference {
    type Err = MalformedReference;

    fn from_str(text: &str) -> Result<Self, Self::Err> {
        let (section, number) = text.rsplit_once(':').ok_or(ITEM_SHAPE)?;
        Ok(Self {
            section: section.parse().map_err(|_| ITEM_SHAPE)?,
            number: whole_number(number).ok_or(ITEM_SHAPE)?,
        })
    }
}

/// From 1 up, in the one way it is written without a sign or leading zeros.
fn whole_number(text: &str) -> Option<usize> {
    text.parse()
        .ok()
        .filter(|number: &usize| *number > 0 && number.to_string() == text)
}

/// `reference` is the full one, up to the outermost heading.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct SectionCandidate {
    pub reference: SectionReference,
    pub line: usize,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum SectionProblem {
    NotFound { known: Vec<SectionReference> },
    Ambiguous { candidates: Vec<SectionCandidate> },
}

/// Every section of a document, in its order.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Sections(Vec<HeadedSection>);

impl Sections {
    #[must_use]
    pub const fn new(sections: Vec<HeadedSection>) -> Self {
        Self(sections)
    }

    #[must_use]
    pub fn all(&self) -> &[HeadedSection] {
        &self.0
    }

    /// The sections with a box, each with its index in [`all`](Self::all).
    pub fn checklists(&self) -> impl Iterator<Item = (usize, &HeadedSection)> {
        self.0
            .iter()
            .enumerate()
            .filter(|(_, section)| section.holds_a_box())
    }

    /// The shortest reference that fits the section at `index` alone.
    #[must_use]
    pub fn reference_of(&self, index: usize) -> Option<SectionReference> {
        let full = self.0.get(index)?.full_reference()?;
        let shortest = full
            .ends()
            .find(|reference| self.fitted_by(reference).len() == 1);
        shortest
    }

    /// The shortest reference of each section that has one.
    #[must_use]
    pub fn references(&self) -> Vec<SectionReference> {
        (0..self.0.len())
            .filter_map(|index| self.reference_of(index))
            .collect()
    }

    /// The index of the one section that `reference` fits.
    ///
    /// # Errors
    ///
    /// A [`SectionProblem`] when it fits none, or several. One that fits
    /// several only in kebab case is ambiguous too.
    pub fn find(
        &self,
        reference: &SectionReference,
    ) -> Result<usize, SectionProblem> {
        let fitted = self.fitted_by(reference);
        match fitted.as_slice() {
            [] => Err(self.not_found(reference)),
            [(index, _)] => Ok(*index),
            _ => Err(ambiguous(fitted)),
        }
    }

    fn not_found(&self, reference: &SectionReference) -> SectionProblem {
        let meant = reference
            .in_kebab_case()
            .map(|reference| self.fitted_by(&reference))
            .unwrap_or_default();
        if meant.len() > 1 {
            ambiguous(meant)
        } else {
            SectionProblem::NotFound {
                known: self.references(),
            }
        }
    }

    fn fitted_by(
        &self,
        reference: &SectionReference,
    ) -> Vec<(usize, SectionCandidate)> {
        self.0
            .iter()
            .enumerate()
            .filter_map(|(index, section)| {
                let full = section.full_reference()?;
                full.0.ends_with(&reference.0).then(|| {
                    let candidate = SectionCandidate {
                        reference: full,
                        line: section.line,
                    };
                    (index, candidate)
                })
            })
            .collect()
    }
}

fn ambiguous(fitted: Vec<(usize, SectionCandidate)>) -> SectionProblem {
    SectionProblem::Ambiguous {
        candidates: fitted
            .into_iter()
            .map(|(_, candidate)| candidate)
            .collect(),
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum UnreadableDocument {
    /// The frontmatter never closes, so nothing says where the body starts.
    UnclosedFrontmatter,
    /// `line` has a carriage return without a line feed. Markdown ends a line
    /// there, and most other readers do not.
    LoneCarriageReturn { line: usize },
}

pub trait SectionReader {
    /// The sections, with every offset counted in bytes from the start of
    /// `document`.
    ///
    /// # Errors
    ///
    /// An [`UnreadableDocument`] when its lines or its body cannot be told.
    fn read(&self, document: &str) -> Result<Sections, UnreadableDocument>;
}

#[cfg(test)]
mod tests {
    use super::*;

    const NO_REFERENCE: Option<&str> = None;

    /// One section for each path of headings, a box in every one.
    fn sections(paths: &[&[&str]]) -> Sections {
        Sections::new(
            paths
                .iter()
                .enumerate()
                .map(|(index, path)| section(path, index + 1))
                .collect(),
        )
    }

    fn section(path: &[&str], line: usize) -> HeadedSection {
        HeadedSection {
            headings: path.iter().map(|text| (*text).to_owned()).collect(),
            span: 0..0,
            line,
            items: vec![item(Vec::new()), item(vec![boxed_item()])],
        }
    }

    fn item(nested: Vec<ChecklistItem>) -> ChecklistItem {
        ChecklistItem {
            text: String::new(),
            tick_box: None,
            nested,
            span: 0..0,
        }
    }

    fn boxed_item() -> ChecklistItem {
        ChecklistItem {
            tick_box: Some(TickBox {
                state: BoxState::Ticked,
                state_offset: 0,
            }),
            ..item(Vec::new())
        }
    }

    fn references(sections: &Sections) -> Vec<Option<String>> {
        (0..sections.all().len())
            .map(|index| {
                sections
                    .reference_of(index)
                    .map(|reference| reference.to_string())
            })
            .collect()
    }

    fn assert_references(paths: &[&[&str]], expected: &[Option<&str>]) {
        let sections = sections(paths);

        let expected: Vec<_> = expected
            .iter()
            .map(|reference| reference.map(str::to_owned))
            .collect();
        assert_eq!(references(&sections), expected, "{paths:?}");
        for (index, reference) in expected.iter().enumerate() {
            if let Some(reference) = reference {
                assert_eq!(find(&sections, reference), Ok(index));
            }
        }
    }

    fn find(
        sections: &Sections,
        reference: &str,
    ) -> Result<usize, SectionProblem> {
        sections.find(&SectionReference(
            reference.split('/').map(str::to_owned).collect(),
        ))
    }

    fn candidate(reference: &str, line: usize) -> SectionCandidate {
        SectionCandidate {
            reference: SectionReference(
                reference.split('/').map(str::to_owned).collect(),
            ),
            line,
        }
    }

    #[test]
    fn a_heading_is_named_in_kebab_case() {
        for (heading, name) in [
            ("Acceptance Criteria", "acceptance-criteria"),
            (
                "config set and the store crate",
                "config-set-and-the-store-crate",
            ),
            ("End-to-end proof (ADR-0045)", "end-to-end-proof-adr-0045"),
            ("The calibration's outcome", "the-calibrations-outcome"),
            ("The calibration’s outcome", "the-calibrations-outcome"),
            (
                "Agent invocation (0115 / 0116)",
                "agent-invocation-0115-0116",
            ),
            ("List view + sort", "list-view-sort"),
            ("2. Parity", "2-parity"),
            ("last_updated", "last-updated"),
            ("  -- Edges! --  ", "edges"),
            ("42", "42"),
            ("Null", "null"),
        ] {
            assert_references(&[&[heading]], &[Some(name)]);
        }
    }

    #[test]
    fn letters_of_every_script_stay_in_a_name() {
        for (heading, name) in [
            ("Critères d'acceptation", "critères-dacceptation"),
            (
                "Crite\u{300}res d'acceptation",
                "crite\u{300}res-dacceptation",
            ),
            ("Re\u{301}sume\u{36f}", "re\u{301}sume\u{36f}"),
            ("Κριτήρια αποδοχής", "κριτήρια-αποδοχής"),
            ("受け入れ基準", "受け入れ基準"),
            ("معايير القبول", "معايير-القبول"),
            ("ÜBERGABE", "übergabe"),
        ] {
            assert_references(&[&[heading]], &[Some(name)]);
        }
    }

    #[test]
    fn a_heading_without_a_letter_or_a_digit_has_no_name() {
        for heading in ["???", "🎉", "", "—", "'", "\u{301}"] {
            assert_references(&[&[heading]], &[NO_REFERENCE]);
        }
    }

    #[test]
    fn the_text_above_the_first_heading_has_no_reference() {
        assert_references(&[&[], &["Title"]], &[NO_REFERENCE, Some("title")]);
    }

    #[test]
    fn a_name_used_once_is_the_whole_reference() {
        assert_references(
            &[
                &["Title"],
                &["Title", "Release"],
                &["Title", "Release", "Before merge"],
            ],
            &[Some("title"), Some("release"), Some("before-merge")],
        );
    }

    #[test]
    fn a_name_used_twice_takes_its_parents_in_front() {
        assert_references(
            &[
                &["Title", "Requirements", "Filter"],
                &["Title", "Criteria", "Filter"],
            ],
            &[Some("requirements/filter"), Some("criteria/filter")],
        );
    }

    #[test]
    fn as_many_parents_are_taken_as_tell_the_sections_apart() {
        assert_references(
            &[
                &["Title", "Web", "Search", "Filter"],
                &["Title", "Mobile", "Search", "Filter"],
            ],
            &[Some("web/search/filter"), Some("mobile/search/filter")],
        );
    }

    #[test]
    fn a_name_of_a_section_without_a_box_counts() {
        let mut all = sections(&[
            &["Title", "Requirements", "Filter"],
            &["Title", "Criteria", "Filter"],
        ])
        .all()
        .to_vec();
        let with_every_box = references(&Sections::new(all.clone()));
        all[0].items = vec![item(vec![item(Vec::new())])];

        let with_one_box = Sections::new(all);

        assert_eq!(references(&with_one_box), with_every_box);
        let listed: Vec<_> = with_one_box
            .checklists()
            .map(|(index, _)| with_one_box.reference_of(index))
            .collect();
        assert_eq!(
            listed,
            [Some(SectionReference(vec![
                "criteria".to_owned(),
                "filter".to_owned()
            ]))]
        );
    }

    #[test]
    fn sections_with_equal_paths_have_no_reference() {
        let paths: &[&[&str]] =
            &[&["Title", "Parity"], &["Title", "Parity"], &["Title"]];
        assert_references(paths, &[NO_REFERENCE, NO_REFERENCE, Some("title")]);

        assert_eq!(
            find(&sections(paths), "title/parity"),
            Err(SectionProblem::Ambiguous {
                candidates: vec![
                    candidate("title/parity", 1),
                    candidate("title/parity", 2),
                ]
            })
        );
    }

    #[test]
    fn the_text_of_a_heading_that_stands_twice_fits_both_sections() {
        let sections = sections(&[
            &["Title"],
            &["Title", "Checks"],
            &["Title", "Release", "Checks"],
            &["Title", "Release"],
        ]);

        for reference in ["Checks", "checks"] {
            assert_eq!(
                find(&sections, reference),
                Err(SectionProblem::Ambiguous {
                    candidates: vec![
                        candidate("title/checks", 2),
                        candidate("title/release/checks", 3),
                    ]
                }),
                "{reference}"
            );
        }
    }

    #[test]
    fn a_path_that_ends_another_has_no_reference() {
        let paths: &[&[&str]] = &[&["Parity"], &["Release", "Parity"]];
        assert_references(paths, &[NO_REFERENCE, Some("release/parity")]);

        assert_eq!(
            find(&sections(paths), "parity"),
            Err(SectionProblem::Ambiguous {
                candidates: vec![
                    candidate("parity", 1),
                    candidate("release/parity", 2),
                ]
            })
        );
    }

    #[test]
    fn a_longer_reference_than_needed_is_found() {
        let sections = sections(&[&["Title"], &["Title", "Release", "Parity"]]);

        for reference in ["parity", "release/parity", "title/release/parity"] {
            assert_eq!(find(&sections, reference), Ok(1), "{reference}");
        }
    }

    #[test]
    fn an_unnamed_heading_is_left_out_of_the_references_below_it() {
        assert_references(
            &[
                &["Release", "???"],
                &["Release", "???", "Parity"],
                &["Web", "Parity"],
                &["Release"],
            ],
            &[
                NO_REFERENCE,
                Some("release/parity"),
                Some("web/parity"),
                Some("release"),
            ],
        );
    }

    #[test]
    fn a_reference_that_fits_nothing_is_met_with_those_that_do() {
        let sections = sections(&[
            &["Title"],
            &["Title", "One", "Same"],
            &["Title", "???"],
            &["Title", "Two", "Same"],
        ]);

        for reference in [
            "Title",
            "one",
            "title/same",
            "same/one",
            "titl",
            "null",
            "other/title",
        ] {
            assert_eq!(
                find(&sections, reference),
                Err(SectionProblem::NotFound {
                    known: ["title", "one/same", "two/same"]
                        .iter()
                        .map(|known| candidate(known, 0).reference)
                        .collect()
                }),
                "{reference}"
            );
        }
    }

    #[test]
    fn a_document_without_a_heading_knows_no_reference() {
        assert_eq!(
            find(&sections(&[]), "title"),
            Err(SectionProblem::NotFound { known: Vec::new() })
        );
        assert_eq!(sections(&[]).reference_of(0), None);
    }

    #[test]
    fn a_reference_is_read_as_it_is_written() {
        for text in ["parity", "release/parity", "Not a name", "κριτήρια"]
        {
            let read = text.parse::<SectionReference>();

            assert_eq!(
                read.map(|reference| reference.to_string()),
                Ok(text.to_owned())
            );
        }
    }

    #[test]
    fn a_reference_written_as_its_headings_has_a_kebab_case_form() {
        for (text, form) in [
            ("Acceptance Criteria", Some("acceptance-criteria")),
            ("Release/Before we ship", Some("release/before-we-ship")),
            ("parity", Some("parity")),
            ("Release/???", None),
        ] {
            let reference = text.parse::<SectionReference>();

            assert_eq!(
                reference.map(|reference| reference
                    .in_kebab_case()
                    .map(|form| form.to_string())),
                Ok(form.map(str::to_owned))
            );
        }
    }

    #[test]
    fn a_reference_has_no_empty_part() {
        for text in ["", "/", "/parity", "release/", "release//parity"] {
            assert_eq!(
                text.parse::<SectionReference>(),
                Err(SECTION_SHAPE),
                "{text:?}"
            );
        }
    }

    #[test]
    fn an_item_reference_is_read_as_it_is_written() {
        for (text, section, number) in [
            ("parity:3", "parity", 3),
            ("release/before-merge:1", "release/before-merge", 1),
            ("checks/2:10", "checks/2", 10),
            ("Acceptance Criteria:3", "Acceptance Criteria", 3),
            ("a:b:1", "a:b", 1),
        ] {
            let read = text.parse::<ItemReference>();

            assert_eq!(
                read.as_ref().map(ToString::to_string),
                Ok(text.to_owned())
            );
            assert_eq!(
                read,
                Ok(ItemReference {
                    section: candidate(section, 0).reference,
                    number
                })
            );
        }
    }

    #[test]
    fn an_item_reference_of_another_shape_is_malformed() {
        for text in [
            "",
            ":",
            "parity",
            "parity:",
            ":1",
            "parity:0",
            "parity:01",
            "parity:1.",
            "parity:.1",
            "parity:+1",
            "parity:-1",
            "parity: 1",
            "parity:a",
            "parity:99999999999999999999",
            "parity:1/",
            "/parity:1",
            "release//parity:1",
        ] {
            assert_eq!(
                text.parse::<ItemReference>(),
                Err(ITEM_SHAPE),
                "{text:?}"
            );
        }
    }

    #[test]
    fn the_blank_lines_that_end_a_text_are_not_counted() {
        for (text, length) in [
            ("- a\n\n", 4),
            ("- a\n\n  b\n \t\r\n\n", 9),
            ("- a", 3),
            ("\n \n", 0),
            ("", 0),
        ] {
            assert_eq!(length_without_blank_end(text), length, "{text:?}");
        }
    }

    #[test]
    fn a_text_is_one_line_with_single_spaces() {
        assert_eq!(plain_text(" a \t b\r\n  c\n"), "a b c");
        assert_eq!(plain_text("a\u{a0}\u{a0}b"), "a\u{a0}\u{a0}b");
        assert_eq!(plain_text(" \n"), "");
    }
}
