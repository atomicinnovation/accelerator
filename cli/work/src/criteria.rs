//! The acceptance criteria of a work item: how one is named, the changes a
//! request makes to their boxes, and their move to a follow-up item.

use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::ops::Range;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum BoxState {
    Ticked,
    Unticked,
}

impl BoxState {
    const fn mark(self) -> &'static str {
        match self {
            Self::Ticked => "x",
            Self::Unticked => " ",
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct TickBox {
    pub state: BoxState,
    pub state_offset: usize,
}

/// `span` covers whole lines and leaves out the blank lines that follow.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Criterion {
    pub text: String,
    pub tick_box: Option<TickBox>,
    pub span: Range<usize>,
}

impl Criterion {
    fn starting_at(&self, start: usize) -> Self {
        Self {
            text: self.text.clone(),
            tick_box: self.tick_box.map(|tick_box| TickBox {
                state_offset: tick_box.state_offset - self.span.start + start,
                ..tick_box
            }),
            span: start..start + self.span.len(),
        }
    }

    fn is_read_as(&self, expected: &Self) -> bool {
        self.span == expected.span
            && self.tick_box == expected.tick_box
            && normalised(&self.text) == normalised(&expected.text)
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct CriteriaSection {
    pub span: Range<usize>,
    pub criteria: Vec<Criterion>,
}

impl CriteriaSection {
    #[must_use]
    pub fn numbered(&self) -> Vec<NumberedCriterion> {
        self.criteria
            .iter()
            .enumerate()
            .map(|(index, criterion)| NumberedCriterion {
                number: index + 1,
                text: normalised(&criterion.text),
                state: criterion.tick_box.map(|tick_box| tick_box.state),
            })
            .collect()
    }
}

/// Each run of spaces, tabs and line breaks read as one space, and none at
/// either end. A non-breaking space is part of the text.
fn normalised(text: &str) -> String {
    text.split([' ', '\t', '\r', '\n'])
        .filter(|word| !word.is_empty())
        .collect::<Vec<_>>()
        .join(" ")
}

pub trait CriteriaReader {
    /// `None` when the document has no Acceptance Criteria section.
    fn read(&self, document: &str) -> Option<CriteriaSection>;
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum CriterionReference {
    Number(usize),
    Matching(String),
    Previewed {
        number: usize,
        text: String,
        state: Option<BoxState>,
    },
}

#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct CriteriaRequest {
    pub ticks: Vec<CriterionReference>,
    pub unticks: Vec<CriterionReference>,
}

/// The criteria to move to a follow-up item, and the changes to make to those
/// that stay.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct MoveRequest {
    pub moves: Vec<CriterionReference>,
    pub changes: CriteriaRequest,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ItemDocuments {
    pub source: String,
    pub follow_up: String,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ItemRole {
    Source,
    FollowUp,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct NumberedCriterion {
    pub number: usize,
    pub text: String,
    pub state: Option<BoxState>,
}

/// A criterion to move, beside one the follow-up already has with its text.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct HeldCriterion {
    pub moved: NumberedCriterion,
    pub held: NumberedCriterion,
    /// Whether the two are the same in every line and in the box.
    pub is_same: bool,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum CriteriaRefusal {
    SectionMissing {
        item: ItemRole,
    },
    NotFound {
        reference: CriterionReference,
    },
    Ambiguous {
        matching: String,
        candidates: Vec<NumberedCriterion>,
    },
    Changed {
        previewed: NumberedCriterion,
        now: Option<NumberedCriterion>,
    },
    Conflict {
        criterion: NumberedCriterion,
    },
    NoBox {
        criterion: NumberedCriterion,
    },
    MovedTwice {
        first: NumberedCriterion,
        second: NumberedCriterion,
    },
    AlreadyHeld {
        criteria: Vec<HeldCriterion>,
    },
    Misplaced {
        item: ItemRole,
        criterion: Option<NumberedCriterion>,
    },
}

impl CriteriaRefusal {
    const fn rank(&self) -> usize {
        match self {
            Self::SectionMissing { .. } => 0,
            Self::NotFound { .. } => 1,
            Self::Ambiguous { .. } => 2,
            Self::Changed { .. } => 3,
            Self::Conflict { .. } => 4,
            Self::NoBox { .. } => 5,
            Self::MovedTwice { .. } => 6,
            Self::AlreadyHeld { .. } => 7,
            Self::Misplaced { .. } => 8,
        }
    }
}

/// Ticks and unticks the criteria `request` names, changing nothing else.
///
/// # Errors
///
/// The [`CriteriaRefusal`] that ranks first, in the order of its variants,
/// among those the request gives rise to.
pub fn change_criteria(
    document: &str,
    request: &CriteriaRequest,
    reader: &dyn CriteriaReader,
) -> Result<String, CriteriaRefusal> {
    let mut source = EditedItem::read(ItemRole::Source, document, reader)?;
    let mut refusals = Vec::new();
    let marks = marks(&source.section.numbered(), request, &mut refusals);
    refuse_first(refusals)?;

    source.mark(marks);
    source.read_back(reader)
}

/// Moves the criteria `request` names out of the source and to the end of the
/// follow-up's, and makes its other changes to the source.
///
/// # Errors
///
/// As [`change_criteria`], for either document.
pub fn move_criteria(
    before: &ItemDocuments,
    request: &MoveRequest,
    reader: &dyn CriteriaReader,
) -> Result<ItemDocuments, CriteriaRefusal> {
    let mut source =
        EditedItem::read(ItemRole::Source, &before.source, reader)?;
    let mut follow_up =
        EditedItem::read(ItemRole::FollowUp, &before.follow_up, reader)?;

    let criteria = source.section.numbered();
    let mut refusals = Vec::new();
    let marks = marks(&criteria, &request.changes, &mut refusals);
    let moves = moves(&criteria, &request.moves, &mut refusals);
    refusals.extend(
        moves
            .iter()
            .filter(|index| marks.contains_key(index))
            .map(|index| CriteriaRefusal::Conflict {
                criterion: criteria[*index].clone(),
            }),
    );
    refusals.extend(moved_twice(&criteria, &moves));
    refusals.extend(already_held(&source, &moves, &follow_up));
    refuse_first(refusals)?;

    source.mark(marks);
    let taken = source.take_out(&moves);
    follow_up.append(taken);
    Ok(ItemDocuments {
        source: source.read_back(reader)?,
        follow_up: follow_up.read_back(reader)?,
    })
}

fn refuse_first(refusals: Vec<CriteriaRefusal>) -> Result<(), CriteriaRefusal> {
    refusals
        .into_iter()
        .min_by_key(CriteriaRefusal::rank)
        .map_or(Ok(()), Err)
}

/// The state each named criterion is to have, by its index.
fn marks(
    criteria: &[NumberedCriterion],
    request: &CriteriaRequest,
    refusals: &mut Vec<CriteriaRefusal>,
) -> BTreeMap<usize, BoxState> {
    let named = request
        .ticks
        .iter()
        .map(|reference| (reference, BoxState::Ticked))
        .chain(
            request
                .unticks
                .iter()
                .map(|reference| (reference, BoxState::Unticked)),
        );
    let mut marks = BTreeMap::new();
    for (reference, state) in named {
        match resolve(criteria, reference) {
            Ok(index) => {
                let criterion = &criteria[index];
                if marks.insert(index, state).is_some_and(|by| by != state) {
                    refusals.push(CriteriaRefusal::Conflict {
                        criterion: criterion.clone(),
                    });
                }
                if criterion.state.is_none() {
                    refusals.push(CriteriaRefusal::NoBox {
                        criterion: criterion.clone(),
                    });
                }
            }
            Err(refusal) => refusals.push(refusal),
        }
    }
    marks
}

/// The indices of the criteria to move, in the order of the document.
fn moves(
    criteria: &[NumberedCriterion],
    references: &[CriterionReference],
    refusals: &mut Vec<CriteriaRefusal>,
) -> BTreeSet<usize> {
    let mut moves = BTreeSet::new();
    for reference in references {
        match resolve(criteria, reference) {
            Ok(index) => {
                moves.insert(index);
            }
            Err(refusal) => refusals.push(refusal),
        }
    }
    moves
}

fn moved_twice(
    criteria: &[NumberedCriterion],
    moves: &BTreeSet<usize>,
) -> Option<CriteriaRefusal> {
    let mut by_text = BTreeMap::new();
    moves
        .iter()
        .map(|index| &criteria[*index])
        .find_map(|second| {
            by_text.insert(&second.text, second).map(|first| {
                CriteriaRefusal::MovedTwice {
                    first: first.clone(),
                    second: second.clone(),
                }
            })
        })
}

fn already_held(
    source: &EditedItem,
    moves: &BTreeSet<usize>,
    follow_up: &EditedItem,
) -> Option<CriteriaRefusal> {
    let to_move = source.section.numbered();
    let present = follow_up.section.numbered();
    let mut criteria = Vec::new();
    for &index in moves {
        for (held_index, held) in present.iter().enumerate() {
            if held.text == to_move[index].text {
                criteria.push(HeldCriterion {
                    moved: to_move[index].clone(),
                    held: held.clone(),
                    is_same: without_line_ending(source.lines_of(index))
                        == without_line_ending(follow_up.lines_of(held_index)),
                });
            }
        }
    }
    (!criteria.is_empty()).then_some(CriteriaRefusal::AlreadyHeld { criteria })
}

/// The index of the one criterion `reference` names.
fn resolve(
    criteria: &[NumberedCriterion],
    reference: &CriterionReference,
) -> Result<usize, CriteriaRefusal> {
    match reference {
        CriterionReference::Number(number) => number
            .checked_sub(1)
            .filter(|index| *index < criteria.len())
            .ok_or_else(|| CriteriaRefusal::NotFound {
                reference: reference.clone(),
            }),
        CriterionReference::Matching(part) => {
            let part = normalised(part);
            let candidates = indices_where(criteria, |criterion| {
                criterion.text.contains(&part)
            });
            match candidates.as_slice() {
                [] => Err(CriteriaRefusal::NotFound {
                    reference: reference.clone(),
                }),
                [index] => Ok(*index),
                several => Err(CriteriaRefusal::Ambiguous {
                    matching: part,
                    candidates: several
                        .iter()
                        .map(|index| criteria[*index].clone())
                        .collect(),
                }),
            }
        }
        CriterionReference::Previewed {
            number,
            text,
            state,
        } => resolve_previewed(
            criteria,
            NumberedCriterion {
                number: *number,
                text: normalised(text),
                state: *state,
            },
        ),
    }
}

fn resolve_previewed(
    criteria: &[NumberedCriterion],
    previewed: NumberedCriterion,
) -> Result<usize, CriteriaRefusal> {
    let with_text =
        indices_where(criteria, |criterion| criterion.text == previewed.text);
    let at_number = previewed.number.checked_sub(1);
    let meant = match with_text.as_slice() {
        [index] => Some(*index),
        several => several
            .iter()
            .copied()
            .find(|index| Some(*index) == at_number),
    };
    match meant {
        Some(index) if criteria[index].state == previewed.state => Ok(index),
        _ => Err(CriteriaRefusal::Changed {
            now: meant
                .or(at_number)
                .and_then(|index| criteria.get(index))
                .cloned(),
            previewed,
        }),
    }
}

fn indices_where(
    criteria: &[NumberedCriterion],
    is_meant: impl Fn(&NumberedCriterion) -> bool,
) -> Vec<usize> {
    criteria
        .iter()
        .enumerate()
        .filter(|(_, criterion)| is_meant(criterion))
        .map(|(index, _)| index)
        .collect()
}

/// A document while its criteria are edited, and the section it must read back
/// as once they are.
struct EditedItem {
    role: ItemRole,
    text: String,
    section: CriteriaSection,
}

struct TakenCriterion {
    criterion: Criterion,
    lines: String,
}

impl EditedItem {
    fn read(
        role: ItemRole,
        document: &str,
        reader: &dyn CriteriaReader,
    ) -> Result<Self, CriteriaRefusal> {
        let section = reader
            .read(document)
            .ok_or(CriteriaRefusal::SectionMissing { item: role })?;
        Ok(Self {
            role,
            text: document.to_owned(),
            section,
        })
    }

    fn lines_of(&self, index: usize) -> &str {
        &self.text[self.section.criteria[index].span.clone()]
    }

    fn mark(&mut self, marks: BTreeMap<usize, BoxState>) {
        for (index, state) in marks {
            if let Some(tick_box) = &mut self.section.criteria[index].tick_box {
                if tick_box.state != state {
                    tick_box.state = state;
                    let at = tick_box.state_offset;
                    self.text.replace_range(at..=at, state.mark());
                }
            }
        }
    }

    fn take_out(&mut self, indices: &BTreeSet<usize>) -> Vec<TakenCriterion> {
        let mut taken: Vec<_> = indices
            .iter()
            .rev()
            .map(|index| self.take_out_one(*index))
            .collect();
        taken.reverse();
        taken
    }

    /// Takes one of the blank lines too when the criterion stood between two.
    fn take_out_one(&mut self, index: usize) -> TakenCriterion {
        let lines = self.lines_of(index).to_owned();
        let criterion = self.section.criteria.remove(index);
        let Range { start, mut end } = criterion.span;
        let line_before = self.text[..start].split_inclusive('\n').next_back();
        let line_after = self.text[end..].split_inclusive('\n').next();
        if let (Some(before), Some(after)) = (line_before, line_after) {
            if is_blank(before) && is_blank(after) {
                end += after.len();
            }
        }
        self.text.replace_range(start..end, "");
        let removed = end - start;
        for later in &mut self.section.criteria[index..] {
            *later = later.starting_at(later.span.start - removed);
        }
        self.section.span.end -= removed;
        TakenCriterion { criterion, lines }
    }

    /// Puts `taken` directly after the last criterion, or a blank line after
    /// the section's content when it has none.
    fn append(&mut self, taken: Vec<TakenCriterion>) {
        let newline = line_ending_of(&self.text);
        let section = self.section.span.clone();
        let is_first = self.section.criteria.is_empty();
        let at = self.section.criteria.last().map_or_else(
            || {
                section.start
                    + length_without_blank_end(&self.text[section.clone()])
            },
            |last| last.span.end,
        );
        let mut added = String::new();
        if !self.text[..at].ends_with('\n') {
            added.push_str(newline);
            if let Some(last) = self.section.criteria.last_mut() {
                last.span.end += newline.len();
            }
        }
        if is_first {
            added.push_str(newline);
        }
        for TakenCriterion { criterion, lines } in taken {
            let mut criterion = criterion.starting_at(at + added.len());
            added.push_str(&lines);
            if !lines.ends_with('\n') {
                added.push_str(newline);
                criterion.span.end += newline.len();
            }
            self.section.criteria.push(criterion);
        }
        let ends_the_file = section.end == self.text.len();
        if is_first && !ends_the_file && at == section.end {
            added.push_str(newline);
        }
        let replaced = if is_first && ends_the_file {
            at..section.end
        } else {
            at..at
        };
        self.section.span.end = section.end - replaced.len() + added.len();
        self.text.replace_range(replaced, &added);
    }

    fn read_back(
        self,
        reader: &dyn CriteriaReader,
    ) -> Result<String, CriteriaRefusal> {
        let misplaced = |criterion| CriteriaRefusal::Misplaced {
            item: self.role,
            criterion,
        };
        let found = reader.read(&self.text).ok_or_else(|| misplaced(None))?;
        if let Some(index) =
            first_out_of_place(&self.section.criteria, &found.criteria)
        {
            return Err(misplaced(
                self.section.numbered().into_iter().nth(index),
            ));
        }
        if found.span == self.section.span
            && found.criteria.len() == self.section.criteria.len()
        {
            Ok(self.text)
        } else {
            Err(misplaced(None))
        }
    }
}

/// The criterion that was read as part of another, or else the first that
/// was read differently.
fn first_out_of_place(
    expected: &[Criterion],
    found: &[Criterion],
) -> Option<usize> {
    let is_absorbed = |criterion: &Criterion| {
        found
            .iter()
            .all(|found| found.span.start != criterion.span.start)
    };
    expected.iter().position(is_absorbed).or_else(|| {
        (0..expected.len()).find(|&index| {
            !found
                .get(index)
                .is_some_and(|found| found.is_read_as(&expected[index]))
        })
    })
}

const fn is_blank(line: &str) -> bool {
    line.trim_ascii().is_empty()
}

fn length_without_blank_end(text: &str) -> usize {
    let blank_end: usize = text
        .split_inclusive('\n')
        .rev()
        .take_while(|line| is_blank(line))
        .map(str::len)
        .sum();
    text.len() - blank_end
}

fn line_ending_of(document: &str) -> &'static str {
    let first_line = document.split_inclusive('\n').next();
    if first_line.is_some_and(|line| line.ends_with("\r\n")) {
        "\r\n"
    } else {
        "\n"
    }
}

fn without_line_ending(lines: &str) -> &str {
    lines
        .strip_suffix("\r\n")
        .or_else(|| lines.strip_suffix('\n'))
        .unwrap_or(lines)
}

#[cfg(test)]
mod tests {
    use std::cell::RefCell;

    use super::*;

    const DOCUMENT: &str = "\
Intro
- [ ] Searches by title
- [x] Lists the\n  matching items
- Has no box
- [ ] Searches by author
Outro
";

    /// Reads each line starting `- ` as a criterion, with the indented lines
    /// that follow it.
    struct LineReader;

    impl CriteriaReader for LineReader {
        fn read(&self, document: &str) -> Option<CriteriaSection> {
            if document.is_empty() {
                return None;
            }
            let mut criteria: Vec<Criterion> = Vec::new();
            let mut start = 0;
            for line in document.split_inclusive('\n') {
                let end = start + line.len();
                if let Some(item) = line.strip_prefix("- ") {
                    criteria.push(criterion(item, start, end));
                } else if line.starts_with("  ") {
                    if let Some(last) = criteria.last_mut() {
                        last.text.push_str(line);
                        last.span.end = end;
                    }
                }
                start = end;
            }
            Some(CriteriaSection {
                span: 0..document.len(),
                criteria,
            })
        }
    }

    fn criterion(item: &str, start: usize, end: usize) -> Criterion {
        let state = match item.get(..3) {
            Some("[ ]") => Some(BoxState::Unticked),
            Some("[x]" | "[X]") => Some(BoxState::Ticked),
            _ => None,
        };
        Criterion {
            text: state.map_or(item, |_| &item[3..]).to_owned(),
            tick_box: state.map(|state| TickBox {
                state,
                state_offset: start + 3,
            }),
            span: start..end,
        }
    }

    /// Reads the document faithfully once, then as `misread` changes it.
    struct MisreadsTheChange<F> {
        misread: F,
        has_read: RefCell<bool>,
    }

    impl<F: Fn(CriteriaSection) -> Option<CriteriaSection>> CriteriaReader
        for MisreadsTheChange<F>
    {
        fn read(&self, document: &str) -> Option<CriteriaSection> {
            let section = LineReader.read(document)?;
            if self.has_read.replace(true) {
                (self.misread)(section)
            } else {
                Some(section)
            }
        }
    }

    fn number(number: usize) -> CriterionReference {
        CriterionReference::Number(number)
    }

    fn matching(text: &str) -> CriterionReference {
        CriterionReference::Matching(text.to_owned())
    }

    fn previewed(
        number: usize,
        text: &str,
        state: Option<BoxState>,
    ) -> CriterionReference {
        CriterionReference::Previewed {
            number,
            text: text.to_owned(),
            state,
        }
    }

    fn numbered(
        number: usize,
        text: &str,
        state: Option<BoxState>,
    ) -> NumberedCriterion {
        NumberedCriterion {
            number,
            text: text.to_owned(),
            state,
        }
    }

    fn tick(
        document: &str,
        ticks: Vec<CriterionReference>,
    ) -> Result<String, CriteriaRefusal> {
        change(document, ticks, Vec::new())
    }

    fn untick(
        document: &str,
        unticks: Vec<CriterionReference>,
    ) -> Result<String, CriteriaRefusal> {
        change(document, Vec::new(), unticks)
    }

    fn change(
        document: &str,
        ticks: Vec<CriterionReference>,
        unticks: Vec<CriterionReference>,
    ) -> Result<String, CriteriaRefusal> {
        change_criteria(
            document,
            &CriteriaRequest { ticks, unticks },
            &LineReader,
        )
    }

    fn with_first_ticked() -> String {
        DOCUMENT.replace("[ ] Searches by title", "[x] Searches by title")
    }

    #[test]
    fn criteria_are_numbered_from_one_with_their_white_space_folded() {
        let section = LineReader.read(DOCUMENT);

        assert_eq!(
            section.map(|section| section.numbered()),
            Some(vec![
                numbered(1, "Searches by title", Some(BoxState::Unticked)),
                numbered(2, "Lists the matching items", Some(BoxState::Ticked)),
                numbered(3, "Has no box", None),
                numbered(4, "Searches by author", Some(BoxState::Unticked)),
            ])
        );
    }

    #[test]
    fn a_non_breaking_space_is_not_folded() {
        let document = "- [ ] a\u{a0} \tb\n";

        assert_eq!(
            LineReader.read(document).map(|section| section.numbered()),
            Some(vec![numbered(1, "a\u{a0} b", Some(BoxState::Unticked))])
        );
        assert!(matches!(
            tick(document, vec![matching("a b")]),
            Err(CriteriaRefusal::NotFound { .. })
        ));
    }

    #[test]
    fn each_way_of_naming_ticks_the_criterion_it_names() {
        for reference in [
            number(1),
            matching("by title"),
            previewed(1, "Searches by title", Some(BoxState::Unticked)),
        ] {
            assert_eq!(
                tick(DOCUMENT, vec![reference.clone()]),
                Ok(with_first_ticked()),
                "{reference:?}"
            );
        }
    }

    #[test]
    fn unticking_clears_the_box() {
        assert_eq!(
            untick(DOCUMENT, vec![number(2)]),
            Ok(DOCUMENT.replace("[x]", "[ ]"))
        );
    }

    #[test]
    fn a_part_that_spans_a_wrapped_line_matches() {
        for part in ["the matching", "the\n  matching", "the \t matching"] {
            assert_eq!(
                untick(DOCUMENT, vec![matching(part)]),
                Ok(DOCUMENT.replace("[x]", "[ ]")),
                "{part:?}"
            );
        }
    }

    #[test]
    fn a_part_that_matches_nothing_is_not_found() {
        for part in ["Exports", "searches by title"] {
            assert_eq!(
                tick(DOCUMENT, vec![matching(part)]),
                Err(CriteriaRefusal::NotFound {
                    reference: matching(part)
                })
            );
        }
    }

    #[test]
    fn a_part_that_matches_several_lists_them_with_their_numbers() {
        assert_eq!(
            tick(DOCUMENT, vec![matching("Searches by")]),
            Err(CriteriaRefusal::Ambiguous {
                matching: "Searches by".to_owned(),
                candidates: vec![
                    numbered(1, "Searches by title", Some(BoxState::Unticked)),
                    numbered(4, "Searches by author", Some(BoxState::Unticked)),
                ],
            })
        );
    }

    #[test]
    fn a_number_outside_the_criteria_is_not_found() {
        for outside in [0, 5] {
            assert_eq!(
                tick(DOCUMENT, vec![number(outside)]),
                Err(CriteriaRefusal::NotFound {
                    reference: number(outside)
                })
            );
        }
    }

    #[test]
    fn a_previewed_criterion_is_followed_to_its_new_number() {
        let grown = DOCUMENT.replace("Intro\n", "Intro\n- [ ] Added above\n");

        assert_eq!(
            tick(
                &grown,
                vec![previewed(
                    1,
                    "Searches by title",
                    Some(BoxState::Unticked)
                )]
            ),
            Ok(grown.replace("[ ] Searches by title", "[x] Searches by title"))
        );
    }

    #[test]
    fn a_previewed_text_is_compared_with_its_white_space_folded() {
        assert_eq!(
            untick(
                DOCUMENT,
                vec![previewed(
                    2,
                    "Lists  the\nmatching items ",
                    Some(BoxState::Ticked)
                )]
            ),
            Ok(DOCUMENT.replace("[x]", "[ ]"))
        );
    }

    #[test]
    fn of_two_equal_texts_the_one_at_the_previewed_number_is_meant() {
        let twins = "- [ ] Same\n- [ ] Same\n- [ ] Other\n";
        let same =
            |number| vec![previewed(number, "Same", Some(BoxState::Unticked))];

        assert_eq!(
            tick(twins, same(2)),
            Ok("- [ ] Same\n- [x] Same\n- [ ] Other\n".to_owned())
        );
        assert_eq!(
            tick(twins, same(3)),
            Err(CriteriaRefusal::Changed {
                previewed: numbered(3, "Same", Some(BoxState::Unticked)),
                now: Some(numbered(3, "Other", Some(BoxState::Unticked))),
            })
        );
    }

    #[test]
    fn a_previewed_text_that_is_gone_shows_what_the_number_holds_now() {
        for (at, now) in [(3, Some(numbered(3, "Has no box", None))), (9, None)]
        {
            assert_eq!(
                tick(
                    DOCUMENT,
                    vec![previewed(at, "Reworded", Some(BoxState::Unticked))]
                ),
                Err(CriteriaRefusal::Changed {
                    previewed: numbered(
                        at,
                        "Reworded",
                        Some(BoxState::Unticked)
                    ),
                    now,
                })
            );
        }
    }

    #[test]
    fn a_previewed_part_of_a_text_is_not_that_text() {
        assert!(matches!(
            tick(
                DOCUMENT,
                vec![previewed(1, "Searches", Some(BoxState::Unticked))]
            ),
            Err(CriteriaRefusal::Changed { .. })
        ));
    }

    #[test]
    fn a_box_that_differs_from_the_preview_shows_that_criterion_now() {
        for (at, state) in [(1, Some(BoxState::Ticked)), (4, None)] {
            assert_eq!(
                tick(DOCUMENT, vec![previewed(at, "Searches by title", state)]),
                Err(CriteriaRefusal::Changed {
                    previewed: numbered(at, "Searches by title", state),
                    now: Some(numbered(
                        1,
                        "Searches by title",
                        Some(BoxState::Unticked)
                    )),
                })
            );
        }
    }

    #[test]
    fn ticking_and_unticking_one_criterion_conflicts() {
        assert_eq!(
            change(DOCUMENT, vec![number(1)], vec![matching("title")]),
            Err(CriteriaRefusal::Conflict {
                criterion: numbered(
                    1,
                    "Searches by title",
                    Some(BoxState::Unticked)
                )
            })
        );
    }

    #[test]
    fn a_criterion_without_a_box_is_neither_ticked_nor_unticked() {
        let refusal = Err(CriteriaRefusal::NoBox {
            criterion: numbered(3, "Has no box", None),
        });

        assert_eq!(tick(DOCUMENT, vec![number(1), number(3)]), refusal);
        assert_eq!(untick(DOCUMENT, vec![number(3)]), refusal);
    }

    #[test]
    fn a_box_already_in_the_wanted_state_is_left_alone() {
        let capital = DOCUMENT.replace("[x]", "[X]");

        assert_eq!(tick(&capital, vec![number(2)]), Ok(capital.clone()));
        assert_eq!(untick(DOCUMENT, vec![number(1)]), Ok(DOCUMENT.to_owned()));
        assert_eq!(
            tick(DOCUMENT, vec![number(1), number(2)]),
            Ok(with_first_ticked())
        );
    }

    #[test]
    fn naming_a_criterion_twice_is_naming_it_once() {
        assert_eq!(
            tick(DOCUMENT, vec![number(1), matching("title"), number(1)]),
            Ok(with_first_ticked())
        );
    }

    #[test]
    fn references_are_read_against_the_document_before_any_edit() {
        assert_eq!(
            change(
                DOCUMENT,
                vec![
                    number(1),
                    previewed(
                        4,
                        "Searches by author",
                        Some(BoxState::Unticked)
                    )
                ],
                vec![previewed(
                    2,
                    "Lists the matching items",
                    Some(BoxState::Ticked)
                )]
            ),
            Ok(DOCUMENT
                .replace("[x]", "[-]")
                .replace("[ ]", "[x]")
                .replace("[-]", "[ ]"))
        );
    }

    #[test]
    fn a_document_without_the_section_is_refused() {
        assert_eq!(
            tick("", vec![number(1)]),
            Err(CriteriaRefusal::SectionMissing {
                item: ItemRole::Source
            })
        );
    }

    #[test]
    fn the_refusal_that_ranks_first_is_given_whatever_the_request_order() {
        let gone = || previewed(1, "Gone", None);
        let ambiguous = || matching("Searches");

        assert!(matches!(
            tick(DOCUMENT, vec![number(3), gone(), ambiguous(), number(9)]),
            Err(CriteriaRefusal::NotFound { .. })
        ));
        assert!(matches!(
            tick(DOCUMENT, vec![number(3), gone(), ambiguous()]),
            Err(CriteriaRefusal::Ambiguous { .. })
        ));
        assert!(matches!(
            change(DOCUMENT, vec![number(3), gone()], vec![number(3)]),
            Err(CriteriaRefusal::Changed { .. })
        ));
        assert!(matches!(
            change(DOCUMENT, vec![number(3)], vec![number(3)]),
            Err(CriteriaRefusal::Conflict { .. })
        ));
    }

    fn misreading(
        misread: impl Fn(CriteriaSection) -> Option<CriteriaSection>,
    ) -> Result<String, CriteriaRefusal> {
        change_criteria(
            DOCUMENT,
            &CriteriaRequest {
                ticks: vec![number(1)],
                unticks: Vec::new(),
            },
            &MisreadsTheChange {
                misread,
                has_read: RefCell::new(false),
            },
        )
    }

    fn misplaced(
        criterion: Option<NumberedCriterion>,
    ) -> Result<String, CriteriaRefusal> {
        Err(CriteriaRefusal::Misplaced {
            item: ItemRole::Source,
            criterion,
        })
    }

    #[test]
    fn a_criterion_that_does_not_read_back_as_expected_is_misplaced() {
        let second =
            || numbered(2, "Lists the matching items", Some(BoxState::Ticked));
        let misreadings: [fn(&mut Criterion); 3] = [
            |criterion| criterion.text.push_str("and more"),
            |criterion| criterion.tick_box = None,
            |criterion| criterion.span.end += 1,
        ];

        for (case, misread) in misreadings.into_iter().enumerate() {
            assert_eq!(
                misreading(|mut section| {
                    misread(&mut section.criteria[1]);
                    Some(section)
                }),
                misplaced(Some(second())),
                "misreading {case}"
            );
        }
    }

    #[test]
    fn a_criterion_lost_from_the_read_back_is_misplaced() {
        assert_eq!(
            misreading(|mut section| {
                section.criteria.pop();
                Some(section)
            }),
            misplaced(Some(numbered(
                4,
                "Searches by author",
                Some(BoxState::Unticked)
            )))
        );
    }

    #[test]
    fn a_section_that_does_not_read_back_as_expected_is_misplaced() {
        assert_eq!(misreading(|_| None), misplaced(None));
        assert_eq!(
            misreading(|mut section| {
                section.span.end -= 1;
                Some(section)
            }),
            misplaced(None)
        );
        assert_eq!(
            misreading(|mut section| {
                section.criteria.push(section.criteria[2].clone());
                Some(section)
            }),
            misplaced(None)
        );
    }

    const FOLLOW_UP: &str = "Later\n- [ ] Exports the items\nEnd\n";

    fn move_between(
        source: &str,
        follow_up: &str,
        request: &MoveRequest,
    ) -> Result<ItemDocuments, CriteriaRefusal> {
        move_criteria(
            &ItemDocuments {
                source: source.to_owned(),
                follow_up: follow_up.to_owned(),
            },
            request,
            &LineReader,
        )
    }

    fn moving(moves: Vec<CriterionReference>) -> MoveRequest {
        MoveRequest {
            moves,
            changes: CriteriaRequest::default(),
        }
    }

    #[test]
    fn a_moved_criterion_leaves_the_source_and_joins_the_follow_up() {
        for reference in [
            number(2),
            matching("the matching"),
            previewed(2, "Lists the matching items", Some(BoxState::Ticked)),
        ] {
            assert_eq!(
                move_between(DOCUMENT, FOLLOW_UP, &moving(vec![reference])),
                Ok(ItemDocuments {
                    source: DOCUMENT
                        .replace("- [x] Lists the\n  matching items\n", ""),
                    follow_up: FOLLOW_UP.replace(
                        "End",
                        "- [x] Lists the\n  matching items\nEnd"
                    ),
                })
            );
        }
    }

    #[test]
    fn moved_criteria_keep_the_order_of_the_source() {
        let moved = move_between(
            DOCUMENT,
            FOLLOW_UP,
            &moving(vec![number(4), number(1), matching("by author")]),
        );

        assert_eq!(
            moved.map(|after| after.follow_up),
            Ok(FOLLOW_UP.replace(
                "End",
                "- [ ] Searches by title\n- [ ] Searches by author\nEnd"
            ))
        );
    }

    #[test]
    fn the_criteria_that_stay_are_ticked_in_the_same_change() {
        let after = move_between(
            DOCUMENT,
            FOLLOW_UP,
            &MoveRequest {
                moves: vec![number(1)],
                changes: CriteriaRequest {
                    ticks: vec![number(4)],
                    unticks: vec![number(2)],
                },
            },
        );

        assert_eq!(
            after.map(|after| after.source),
            Ok("Intro\n- [ ] Lists the\n  matching items\n- Has no box\n\
                - [x] Searches by author\nOutro\n"
                .to_owned())
        );
    }

    #[test]
    fn moving_and_marking_one_criterion_conflicts() {
        let already_ticked =
            numbered(2, "Lists the matching items", Some(BoxState::Ticked));
        for changes in [
            CriteriaRequest {
                ticks: vec![number(2)],
                unticks: Vec::new(),
            },
            CriteriaRequest {
                ticks: Vec::new(),
                unticks: vec![matching("matching")],
            },
        ] {
            let request = MoveRequest {
                moves: vec![number(2)],
                changes,
            };

            assert_eq!(
                move_between(DOCUMENT, FOLLOW_UP, &request),
                Err(CriteriaRefusal::Conflict {
                    criterion: already_ticked.clone()
                })
            );
        }
    }

    #[test]
    fn two_moved_criteria_with_one_text_are_refused() {
        let twins = "- [ ] Same\n- [x] Same\n- [ ] Other\n";

        assert_eq!(
            move_between(
                twins,
                FOLLOW_UP,
                &moving(vec![number(2), number(3), number(1)])
            ),
            Err(CriteriaRefusal::MovedTwice {
                first: numbered(1, "Same", Some(BoxState::Unticked)),
                second: numbered(2, "Same", Some(BoxState::Ticked)),
            })
        );
        assert!(
            move_between(twins, FOLLOW_UP, &moving(vec![number(2)])).is_ok()
        );
    }

    #[test]
    fn a_text_the_follow_up_holds_is_refused_and_compared() {
        for (held, state, is_same) in [
            (
                "- [x] Lists the\n  matching items\n",
                BoxState::Ticked,
                true,
            ),
            ("- [x] Lists the\n  matching items", BoxState::Ticked, true),
            (
                "- [x] Lists the\n  matching items\r\n",
                BoxState::Ticked,
                true,
            ),
            (
                "- [ ] Lists the\n  matching items\n",
                BoxState::Unticked,
                false,
            ),
            ("- [x] Lists the matching items\n", BoxState::Ticked, false),
        ] {
            assert_eq!(
                move_between(
                    DOCUMENT,
                    &format!("- a\n{held}"),
                    &moving(vec![number(1), number(2)])
                ),
                Err(CriteriaRefusal::AlreadyHeld {
                    criteria: vec![HeldCriterion {
                        moved: numbered(
                            2,
                            "Lists the matching items",
                            Some(BoxState::Ticked)
                        ),
                        held: numbered(
                            2,
                            "Lists the matching items",
                            Some(state)
                        ),
                        is_same,
                    }],
                }),
                "{held:?}"
            );
        }
    }

    #[test]
    fn every_criterion_the_follow_up_holds_is_reported() {
        let refusal = move_between(
            DOCUMENT,
            "- [ ] Searches by author\n- [ ] Searches by title\n",
            &moving(vec![number(1), number(4)]),
        );

        let Err(CriteriaRefusal::AlreadyHeld { criteria }) = refusal else {
            unreachable!("{refusal:?}");
        };
        let pairs: Vec<_> = criteria
            .iter()
            .map(|pair| (pair.moved.number, pair.held.number))
            .collect();
        assert_eq!(pairs, [(1, 2), (4, 1)]);
    }

    #[test]
    fn a_section_missing_from_either_document_names_that_document() {
        for (source, follow_up, item) in [
            (DOCUMENT, "", ItemRole::FollowUp),
            ("", FOLLOW_UP, ItemRole::Source),
            ("", "", ItemRole::Source),
        ] {
            assert_eq!(
                move_between(source, follow_up, &moving(vec![number(9)])),
                Err(CriteriaRefusal::SectionMissing { item })
            );
        }
    }

    #[test]
    fn a_refused_move_is_reported_in_the_order_of_the_refusals() {
        let request = |moves, ticks| MoveRequest {
            moves,
            changes: CriteriaRequest {
                ticks,
                unticks: Vec::new(),
            },
        };
        let source = "- [ ] Same\n- [ ] Same\n- Has no box\n";
        let holding_both = "- [ ] Same\n";
        let twins = || vec![number(1), number(2)];

        assert!(matches!(
            move_between(
                source,
                holding_both,
                &request(twins(), vec![number(9)])
            ),
            Err(CriteriaRefusal::NotFound { .. })
        ));
        assert!(matches!(
            move_between(
                source,
                holding_both,
                &request(twins(), vec![number(3)])
            ),
            Err(CriteriaRefusal::NoBox { .. })
        ));
        assert!(matches!(
            move_between(source, holding_both, &request(twins(), Vec::new())),
            Err(CriteriaRefusal::MovedTwice { .. })
        ));
        assert!(matches!(
            move_between(
                source,
                holding_both,
                &request(vec![number(1)], Vec::new())
            ),
            Err(CriteriaRefusal::AlreadyHeld { .. })
        ));
    }
}
