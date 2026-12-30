//! The checklist items of a work item: how a request names one, the changes it
//! makes to their boxes, and their move to a follow-up item.

use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::ops::Range;

use corpus::checklists::length_without_blank_end;
use corpus::checklists::plain_text;
use corpus::checklists::BoxState;
use corpus::checklists::ChecklistItem;
use corpus::checklists::TickBox;

const fn mark_of(state: BoxState) -> &'static str {
    match state {
        BoxState::Ticked => "x",
        BoxState::Unticked => " ",
    }
}

fn starting_at(item: &ChecklistItem, start: usize) -> ChecklistItem {
    ChecklistItem {
        text: item.text.clone(),
        tick_box: item.tick_box.map(|tick_box| TickBox {
            state_offset: tick_box.state_offset - item.span.start + start,
            ..tick_box
        }),
        span: start..start + item.span.len(),
    }
}

fn is_read_as(found: &ChecklistItem, expected: &ChecklistItem) -> bool {
    found.span == expected.span
        && found.tick_box == expected.tick_box
        && plain_text(&found.text) == plain_text(&expected.text)
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Checklist {
    pub span: Range<usize>,
    pub items: Vec<ChecklistItem>,
}

impl Checklist {
    #[must_use]
    pub fn numbered(&self) -> Vec<NumberedItem> {
        self.items
            .iter()
            .enumerate()
            .map(|(index, item)| NumberedItem {
                number: index + 1,
                text: plain_text(&item.text),
                state: item.tick_box.map(|tick_box| tick_box.state),
            })
            .collect()
    }
}

pub trait ChecklistReader {
    /// The checklist to change, with every offset counted in bytes from the
    /// start of `document`. `None` when it has none.
    fn read(&self, document: &str) -> Option<Checklist>;
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ItemReference {
    Number(usize),
    Matching(String),
    Previewed {
        number: usize,
        text: String,
        state: Option<BoxState>,
    },
}

#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct BoxChanges {
    pub ticks: Vec<ItemReference>,
    pub unticks: Vec<ItemReference>,
}

/// The items to move to a follow-up item, and the changes to make to those
/// that stay.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct MoveRequest {
    pub moves: Vec<ItemReference>,
    pub changes: BoxChanges,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct WorkItemDocuments {
    pub source: String,
    pub follow_up: String,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum WorkItemRole {
    Source,
    FollowUp,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct NumberedItem {
    pub number: usize,
    pub text: String,
    pub state: Option<BoxState>,
}

/// An item as the work item that holds it has it before the change.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct PlacedItem {
    pub work_item: WorkItemRole,
    pub item: NumberedItem,
}

/// An item to move, beside one the follow-up already has with its text.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct HeldItem {
    pub moved: NumberedItem,
    pub held: NumberedItem,
    /// Whether the two are the same in every line and in the box.
    pub is_same: bool,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ChecklistRefusal {
    SectionMissing {
        work_item: WorkItemRole,
    },
    NotFound {
        reference: ItemReference,
    },
    Ambiguous {
        matching: String,
        candidates: Vec<NumberedItem>,
    },
    Changed {
        previewed: NumberedItem,
        now: Option<NumberedItem>,
    },
    /// Several items have the previewed text, and none its number.
    NotAtItsNumber {
        previewed: NumberedItem,
        candidates: Vec<NumberedItem>,
    },
    TickedAndUnticked {
        item: NumberedItem,
    },
    MovedAndMarked {
        item: NumberedItem,
    },
    NoBox {
        item: NumberedItem,
    },
    MovedWithSameText {
        first: NumberedItem,
        second: NumberedItem,
    },
    AlreadyHeld {
        items: Vec<HeldItem>,
    },
    /// `work_item` would not read back as expected after the change.
    Misplaced {
        work_item: WorkItemRole,
        item: Option<PlacedItem>,
    },
}

impl ChecklistRefusal {
    const fn rank(&self) -> usize {
        match self {
            Self::SectionMissing { .. } => 0,
            Self::NotFound { .. } => 1,
            Self::Ambiguous { .. } => 2,
            Self::Changed { .. } | Self::NotAtItsNumber { .. } => 3,
            Self::TickedAndUnticked { .. } | Self::MovedAndMarked { .. } => 4,
            Self::NoBox { .. } => 5,
            Self::MovedWithSameText { .. } => 6,
            Self::AlreadyHeld { .. } => 7,
            Self::Misplaced { .. } => 8,
        }
    }
}

/// Ticks and unticks the items `request` names, changing nothing else.
///
/// # Errors
///
/// The [`ChecklistRefusal`] that ranks first, in the order of its variants,
/// among those the request gives rise to.
pub fn change_checklists(
    document: &str,
    request: &BoxChanges,
    reader: &dyn ChecklistReader,
) -> Result<String, ChecklistRefusal> {
    let mut source =
        EditedDocument::read(WorkItemRole::Source, document, reader)?;
    let mut refusals = Vec::new();
    let marks = marks(&source.numbered(), request, &mut refusals);
    refuse_first(refusals)?;

    source.mark(marks);
    source.read_back(reader)
}

/// Moves the items `request` names out of the source and to the end of the
/// follow-up's, and makes its other changes to the source.
///
/// # Errors
///
/// As [`change_checklists`], for either document.
pub fn move_items(
    before: &WorkItemDocuments,
    request: &MoveRequest,
    reader: &dyn ChecklistReader,
) -> Result<WorkItemDocuments, ChecklistRefusal> {
    let mut source =
        EditedDocument::read(WorkItemRole::Source, &before.source, reader)?;
    let mut follow_up = EditedDocument::read(
        WorkItemRole::FollowUp,
        &before.follow_up,
        reader,
    )?;

    let items = source.numbered();
    let mut refusals = Vec::new();
    let marks = marks(&items, &request.changes, &mut refusals);
    let moves = moves(&items, &request.moves, &mut refusals);
    refusals.extend(
        moves
            .iter()
            .filter(|index| marks.contains_key(index))
            .map(|index| ChecklistRefusal::MovedAndMarked {
                item: items[*index].clone(),
            }),
    );
    refusals.extend(moved_with_same_text(&items, &moves));
    refusals.extend(already_held(&source, &moves, &follow_up));
    refuse_first(refusals)?;

    source.mark(marks);
    let taken = source.take_out(&moves);
    follow_up.append(taken);
    Ok(WorkItemDocuments {
        source: source.read_back(reader)?,
        follow_up: follow_up.read_back(reader)?,
    })
}

fn refuse_first(
    refusals: Vec<ChecklistRefusal>,
) -> Result<(), ChecklistRefusal> {
    refusals
        .into_iter()
        .min_by_key(ChecklistRefusal::rank)
        .map_or(Ok(()), Err)
}

/// The state each named item is to have, by its index.
fn marks(
    items: &[NumberedItem],
    request: &BoxChanges,
    refusals: &mut Vec<ChecklistRefusal>,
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
        match resolve(items, reference) {
            Ok(index) => {
                let item = &items[index];
                if marks.insert(index, state).is_some_and(|by| by != state) {
                    refusals.push(ChecklistRefusal::TickedAndUnticked {
                        item: item.clone(),
                    });
                }
                if item.state.is_none() {
                    refusals
                        .push(ChecklistRefusal::NoBox { item: item.clone() });
                }
            }
            Err(refusal) => refusals.push(refusal),
        }
    }
    marks
}

/// The indices of the items to move, in the order of the document.
fn moves(
    items: &[NumberedItem],
    references: &[ItemReference],
    refusals: &mut Vec<ChecklistRefusal>,
) -> BTreeSet<usize> {
    let mut moves = BTreeSet::new();
    for reference in references {
        match resolve(items, reference) {
            Ok(index) => {
                moves.insert(index);
            }
            Err(refusal) => refusals.push(refusal),
        }
    }
    moves
}

fn moved_with_same_text(
    items: &[NumberedItem],
    moves: &BTreeSet<usize>,
) -> Option<ChecklistRefusal> {
    let mut by_text = BTreeMap::new();
    moves.iter().map(|index| &items[*index]).find_map(|second| {
        by_text.insert(&second.text, second).map(|first| {
            ChecklistRefusal::MovedWithSameText {
                first: first.clone(),
                second: second.clone(),
            }
        })
    })
}

fn already_held(
    source: &EditedDocument,
    moves: &BTreeSet<usize>,
    follow_up: &EditedDocument,
) -> Option<ChecklistRefusal> {
    let to_move = source.numbered();
    let present = follow_up.numbered();
    let mut items = Vec::new();
    for &index in moves {
        for (held_index, held) in present.iter().enumerate() {
            if held.text == to_move[index].text {
                items.push(HeldItem {
                    moved: to_move[index].clone(),
                    held: held.clone(),
                    is_same: without_line_ending(source.lines_of(index))
                        == without_line_ending(follow_up.lines_of(held_index)),
                });
            }
        }
    }
    (!items.is_empty()).then_some(ChecklistRefusal::AlreadyHeld { items })
}

/// The index of the one item `reference` names.
fn resolve(
    items: &[NumberedItem],
    reference: &ItemReference,
) -> Result<usize, ChecklistRefusal> {
    match reference {
        ItemReference::Number(number) => number
            .checked_sub(1)
            .filter(|index| *index < items.len())
            .ok_or_else(|| ChecklistRefusal::NotFound {
                reference: reference.clone(),
            }),
        ItemReference::Matching(part) => {
            let part = plain_text(part);
            let candidates =
                indices_where(items, |item| item.text.contains(&part));
            match candidates.as_slice() {
                [] => Err(ChecklistRefusal::NotFound {
                    reference: reference.clone(),
                }),
                [index] => Ok(*index),
                several => Err(ChecklistRefusal::Ambiguous {
                    matching: part,
                    candidates: several
                        .iter()
                        .map(|index| items[*index].clone())
                        .collect(),
                }),
            }
        }
        ItemReference::Previewed {
            number,
            text,
            state,
        } => resolve_previewed(
            items,
            NumberedItem {
                number: *number,
                text: plain_text(text),
                state: *state,
            },
        ),
    }
}

fn resolve_previewed(
    items: &[NumberedItem],
    previewed: NumberedItem,
) -> Result<usize, ChecklistRefusal> {
    let with_text = indices_where(items, |item| item.text == previewed.text);
    let at_number = previewed.number.checked_sub(1);
    let meant = match with_text.as_slice() {
        [] => None,
        [index] => Some(*index),
        several => {
            let at_its_number =
                several.iter().find(|index| Some(**index) == at_number);
            let Some(index) = at_its_number else {
                return Err(ChecklistRefusal::NotAtItsNumber {
                    previewed,
                    candidates: several
                        .iter()
                        .map(|index| items[*index].clone())
                        .collect(),
                });
            };
            Some(*index)
        }
    };
    match meant {
        Some(index) if items[index].state == previewed.state => Ok(index),
        _ => Err(ChecklistRefusal::Changed {
            now: meant
                .or(at_number)
                .and_then(|index| items.get(index))
                .cloned(),
            previewed,
        }),
    }
}

fn indices_where(
    items: &[NumberedItem],
    is_meant: impl Fn(&NumberedItem) -> bool,
) -> Vec<usize> {
    items
        .iter()
        .enumerate()
        .filter(|(_, item)| is_meant(item))
        .map(|(index, _)| index)
        .collect()
}

/// A document while its items are edited, and the section it must read back
/// as once they are.
struct EditedDocument {
    role: WorkItemRole,
    text: String,
    span: Range<usize>,
    items: Vec<EditedItem>,
}

struct EditedItem {
    before: PlacedItem,
    now: ChecklistItem,
}

/// Where items are put in, and what goes around them.
struct Gap {
    replaced: Range<usize>,
    before: String,
    after: &'static str,
}

struct TakenItem {
    item: EditedItem,
    lines: String,
}

impl EditedDocument {
    fn read(
        role: WorkItemRole,
        document: &str,
        reader: &dyn ChecklistReader,
    ) -> Result<Self, ChecklistRefusal> {
        let section = reader
            .read(document)
            .ok_or(ChecklistRefusal::SectionMissing { work_item: role })?;
        let items = section
            .numbered()
            .into_iter()
            .zip(section.items)
            .map(|(item, now)| EditedItem {
                before: PlacedItem {
                    work_item: role,
                    item,
                },
                now,
            })
            .collect();
        Ok(Self {
            role,
            text: document.to_owned(),
            span: section.span,
            items,
        })
    }

    /// The items as they were before any edit.
    fn numbered(&self) -> Vec<NumberedItem> {
        self.items
            .iter()
            .map(|item| item.before.item.clone())
            .collect()
    }

    fn lines_of(&self, index: usize) -> &str {
        &self.text[self.items[index].now.span.clone()]
    }

    fn mark(&mut self, marks: BTreeMap<usize, BoxState>) {
        for (index, state) in marks {
            if let Some(tick_box) = &mut self.items[index].now.tick_box {
                if tick_box.state != state {
                    tick_box.state = state;
                    let at = tick_box.state_offset;
                    self.text.replace_range(at..=at, mark_of(state));
                }
            }
        }
    }

    fn take_out(&mut self, indices: &BTreeSet<usize>) -> Vec<TakenItem> {
        let mut taken: Vec<_> = indices
            .iter()
            .rev()
            .map(|index| self.take_out_one(*index))
            .collect();
        taken.reverse();
        taken
    }

    /// Takes one of the blank lines too when the item stood between two.
    fn take_out_one(&mut self, index: usize) -> TakenItem {
        let lines = self.lines_of(index).to_owned();
        let item = self.items.remove(index);
        let Range { start, mut end } = item.now.span;
        let line_before = self.text[..start].split_inclusive('\n').next_back();
        let line_after = self.text[end..].split_inclusive('\n').next();
        if let (Some(before), Some(after)) = (line_before, line_after) {
            if is_blank(before) && is_blank(after) {
                end += after.len();
            }
        }
        self.text.replace_range(start..end, "");
        let removed = end - start;
        for EditedItem { now, .. } in &mut self.items[index..] {
            *now = starting_at(now, now.span.start - removed);
        }
        self.span.end -= removed;
        TakenItem { item, lines }
    }

    /// The ending of the section's heading, or of the document's first line
    /// when the heading has none. An edit of the frontmatter can leave the
    /// two different.
    fn line_ending(&self) -> &'static str {
        let is_ended = |line: &&str| line.ends_with('\n');
        let heading = self.text[self.span.start..].split_inclusive('\n');
        let first = self.text.split_inclusive('\n');
        heading.take(1).chain(first.take(1)).find(is_ended).map_or(
            "\n",
            |line| {
                if line.ends_with("\r\n") {
                    "\r\n"
                } else {
                    "\n"
                }
            },
        )
    }

    /// Puts `taken` directly after the last item, or a blank line after
    /// the section's content when it has none.
    fn append(&mut self, taken: Vec<TakenItem>) {
        let newline = self.line_ending();
        let Gap {
            replaced,
            before,
            after,
        } = self.gap_after_the_last(newline);
        let mut added = before;
        for TakenItem { mut item, lines } in taken {
            item.now = starting_at(&item.now, replaced.start + added.len());
            added.push_str(&lines);
            if !lines.ends_with('\n') {
                added.push_str(newline);
                item.now.span.end += newline.len();
            }
            self.items.push(item);
        }
        added.push_str(after);
        self.span.end = self.span.end - replaced.len() + added.len();
        self.text.replace_range(replaced, &added);
    }

    fn gap_after_the_last(&mut self, newline: &'static str) -> Gap {
        let Some(EditedItem { now: last, .. }) = self.items.last_mut() else {
            return self.gap_for_the_first(newline);
        };
        let at = last.span.end;
        let mut before = String::new();
        if !self.text[..at].ends_with('\n') {
            before.push_str(newline);
            last.span.end += newline.len();
        }
        Gap {
            replaced: at..at,
            before,
            after: "",
        }
    }

    fn gap_for_the_first(&self, newline: &'static str) -> Gap {
        let Range { start, end } = self.span;
        let content = length_without_blank_end(&self.text[start..end]);
        let at = start + content;
        let ends_its_line = self.text[..at].ends_with('\n');
        let ends_the_file = end == self.text.len();
        Gap {
            replaced: at..if ends_the_file { end } else { at },
            before: newline.repeat(if ends_its_line { 1 } else { 2 }),
            after: if at == end && !ends_the_file {
                newline
            } else {
                ""
            },
        }
    }

    fn read_back(
        self,
        reader: &dyn ChecklistReader,
    ) -> Result<String, ChecklistRefusal> {
        let misplaced = |item| ChecklistRefusal::Misplaced {
            work_item: self.role,
            item,
        };
        let found = reader.read(&self.text).ok_or_else(|| misplaced(None))?;
        if let Some(index) = first_out_of_place(&self.items, &found.items) {
            return Err(misplaced(Some(self.items[index].before.clone())));
        }
        if found.span == self.span && found.items.len() == self.items.len() {
            Ok(self.text)
        } else {
            Err(misplaced(None))
        }
    }
}

/// The item that was read as part of another, or else the first that
/// was read differently.
fn first_out_of_place(
    expected: &[EditedItem],
    found: &[ChecklistItem],
) -> Option<usize> {
    let is_absorbed = |item: &EditedItem| {
        found
            .iter()
            .all(|found| found.span.start != item.now.span.start)
    };
    expected.iter().position(is_absorbed).or_else(|| {
        (0..expected.len()).find(|&index| {
            !found
                .get(index)
                .is_some_and(|found| is_read_as(found, &expected[index].now))
        })
    })
}

const fn is_blank(line: &str) -> bool {
    line.trim_ascii().is_empty()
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

    /// Reads each line starting `- ` as an item, with the indented lines
    /// that follow it.
    struct LineReader;

    impl ChecklistReader for LineReader {
        fn read(&self, document: &str) -> Option<Checklist> {
            if document.is_empty() {
                return None;
            }
            let mut items: Vec<ChecklistItem> = Vec::new();
            let mut start = 0;
            for line in document.split_inclusive('\n') {
                let end = start + line.len();
                if let Some(item) = line.strip_prefix("- ") {
                    items.push(read_item(item, start, end));
                } else if line.starts_with("  ") {
                    if let Some(last) = items.last_mut() {
                        last.text.push_str(line);
                        last.span.end = end;
                    }
                }
                start = end;
            }
            Some(Checklist {
                span: 0..document.len(),
                items,
            })
        }
    }

    fn read_item(item: &str, start: usize, end: usize) -> ChecklistItem {
        let state = match item.get(..3) {
            Some("[ ]") => Some(BoxState::Unticked),
            Some("[x]" | "[X]") => Some(BoxState::Ticked),
            _ => None,
        };
        ChecklistItem {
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

    impl<F: Fn(Checklist) -> Option<Checklist>> ChecklistReader
        for MisreadsTheChange<F>
    {
        fn read(&self, document: &str) -> Option<Checklist> {
            let section = LineReader.read(document)?;
            if self.has_read.replace(true) {
                (self.misread)(section)
            } else {
                Some(section)
            }
        }
    }

    fn number(number: usize) -> ItemReference {
        ItemReference::Number(number)
    }

    fn matching(text: &str) -> ItemReference {
        ItemReference::Matching(text.to_owned())
    }

    fn previewed(
        number: usize,
        text: &str,
        state: Option<BoxState>,
    ) -> ItemReference {
        ItemReference::Previewed {
            number,
            text: text.to_owned(),
            state,
        }
    }

    fn numbered(
        number: usize,
        text: &str,
        state: Option<BoxState>,
    ) -> NumberedItem {
        NumberedItem {
            number,
            text: text.to_owned(),
            state,
        }
    }

    fn tick(
        document: &str,
        ticks: Vec<ItemReference>,
    ) -> Result<String, ChecklistRefusal> {
        change(document, ticks, Vec::new())
    }

    fn untick(
        document: &str,
        unticks: Vec<ItemReference>,
    ) -> Result<String, ChecklistRefusal> {
        change(document, Vec::new(), unticks)
    }

    fn change(
        document: &str,
        ticks: Vec<ItemReference>,
        unticks: Vec<ItemReference>,
    ) -> Result<String, ChecklistRefusal> {
        change_checklists(document, &BoxChanges { ticks, unticks }, &LineReader)
    }

    fn with_first_ticked() -> String {
        DOCUMENT.replace("[ ] Searches by title", "[x] Searches by title")
    }

    #[test]
    fn items_are_numbered_from_one_with_their_white_space_folded() {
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
            Err(ChecklistRefusal::NotFound { .. })
        ));
    }

    #[test]
    fn each_way_of_naming_ticks_the_item_it_names() {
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
                Err(ChecklistRefusal::NotFound {
                    reference: matching(part)
                })
            );
        }
    }

    #[test]
    fn a_part_that_matches_several_lists_them_with_their_numbers() {
        assert_eq!(
            tick(DOCUMENT, vec![matching("Searches by")]),
            Err(ChecklistRefusal::Ambiguous {
                matching: "Searches by".to_owned(),
                candidates: vec![
                    numbered(1, "Searches by title", Some(BoxState::Unticked)),
                    numbered(4, "Searches by author", Some(BoxState::Unticked)),
                ],
            })
        );
    }

    #[test]
    fn a_number_outside_the_items_is_not_found() {
        for outside in [0, 5] {
            assert_eq!(
                tick(DOCUMENT, vec![number(outside)]),
                Err(ChecklistRefusal::NotFound {
                    reference: number(outside)
                })
            );
        }
    }

    #[test]
    fn a_previewed_item_is_followed_to_its_new_number() {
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
            Err(ChecklistRefusal::NotAtItsNumber {
                previewed: numbered(3, "Same", Some(BoxState::Unticked)),
                candidates: vec![
                    numbered(1, "Same", Some(BoxState::Unticked)),
                    numbered(2, "Same", Some(BoxState::Unticked)),
                ],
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
                Err(ChecklistRefusal::Changed {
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
            Err(ChecklistRefusal::Changed { .. })
        ));
    }

    #[test]
    fn a_box_that_differs_from_the_preview_shows_that_item_now() {
        for (at, state) in [(1, Some(BoxState::Ticked)), (4, None)] {
            assert_eq!(
                tick(DOCUMENT, vec![previewed(at, "Searches by title", state)]),
                Err(ChecklistRefusal::Changed {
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
    fn ticking_and_unticking_one_item_conflicts() {
        assert_eq!(
            change(DOCUMENT, vec![number(1)], vec![matching("title")]),
            Err(ChecklistRefusal::TickedAndUnticked {
                item: numbered(
                    1,
                    "Searches by title",
                    Some(BoxState::Unticked)
                )
            })
        );
    }

    #[test]
    fn an_item_without_a_box_is_neither_ticked_nor_unticked() {
        let refusal = Err(ChecklistRefusal::NoBox {
            item: numbered(3, "Has no box", None),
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
    fn naming_an_item_twice_is_naming_it_once() {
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
            Err(ChecklistRefusal::SectionMissing {
                work_item: WorkItemRole::Source
            })
        );
    }

    #[test]
    fn the_refusal_that_ranks_first_is_given_whatever_the_request_order() {
        let gone = || previewed(1, "Gone", None);
        let ambiguous = || matching("Searches");

        assert!(matches!(
            tick(DOCUMENT, vec![number(3), gone(), ambiguous(), number(9)]),
            Err(ChecklistRefusal::NotFound { .. })
        ));
        assert!(matches!(
            tick(DOCUMENT, vec![number(3), gone(), ambiguous()]),
            Err(ChecklistRefusal::Ambiguous { .. })
        ));
        assert!(matches!(
            change(DOCUMENT, vec![number(3), gone()], vec![number(3)]),
            Err(ChecklistRefusal::Changed { .. })
        ));
        assert!(matches!(
            change(DOCUMENT, vec![number(3)], vec![number(3)]),
            Err(ChecklistRefusal::TickedAndUnticked { .. })
        ));
    }

    fn misreading(
        misread: impl Fn(Checklist) -> Option<Checklist>,
    ) -> Result<String, ChecklistRefusal> {
        change_checklists(
            DOCUMENT,
            &BoxChanges {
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
        item: Option<NumberedItem>,
    ) -> Result<String, ChecklistRefusal> {
        Err(ChecklistRefusal::Misplaced {
            work_item: WorkItemRole::Source,
            item: item.map(|item| PlacedItem {
                work_item: WorkItemRole::Source,
                item,
            }),
        })
    }

    #[test]
    fn an_item_that_does_not_read_back_as_expected_is_misplaced() {
        let second =
            || numbered(2, "Lists the matching items", Some(BoxState::Ticked));
        let misreadings: [fn(&mut ChecklistItem); 3] = [
            |item| item.text.push_str("and more"),
            |item| item.tick_box = None,
            |item| item.span.end += 1,
        ];

        for (case, misread) in misreadings.into_iter().enumerate() {
            assert_eq!(
                misreading(|mut section| {
                    misread(&mut section.items[1]);
                    Some(section)
                }),
                misplaced(Some(second())),
                "misreading {case}"
            );
        }
    }

    #[test]
    fn an_item_lost_from_the_read_back_is_misplaced() {
        assert_eq!(
            misreading(|mut section| {
                section.items.pop();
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
                section.items.push(section.items[2].clone());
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
    ) -> Result<WorkItemDocuments, ChecklistRefusal> {
        move_items(
            &WorkItemDocuments {
                source: source.to_owned(),
                follow_up: follow_up.to_owned(),
            },
            request,
            &LineReader,
        )
    }

    fn moving(moves: Vec<ItemReference>) -> MoveRequest {
        MoveRequest {
            moves,
            changes: BoxChanges::default(),
        }
    }

    #[test]
    fn a_moved_item_leaves_the_source_and_joins_the_follow_up() {
        for reference in [
            number(2),
            matching("the matching"),
            previewed(2, "Lists the matching items", Some(BoxState::Ticked)),
        ] {
            assert_eq!(
                move_between(DOCUMENT, FOLLOW_UP, &moving(vec![reference])),
                Ok(WorkItemDocuments {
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
    fn moved_items_keep_the_order_of_the_source() {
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
    fn the_items_that_stay_are_ticked_in_the_same_change() {
        let after = move_between(
            DOCUMENT,
            FOLLOW_UP,
            &MoveRequest {
                moves: vec![number(1)],
                changes: BoxChanges {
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
    fn moving_and_marking_one_item_conflicts() {
        let already_ticked =
            numbered(2, "Lists the matching items", Some(BoxState::Ticked));
        for changes in [
            BoxChanges {
                ticks: vec![number(2)],
                unticks: Vec::new(),
            },
            BoxChanges {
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
                Err(ChecklistRefusal::MovedAndMarked {
                    item: already_ticked.clone()
                })
            );
        }
    }

    #[test]
    fn two_moved_items_with_one_text_are_refused() {
        let twins = "- [ ] Same\n- [x] Same\n- [ ] Other\n";

        assert_eq!(
            move_between(
                twins,
                FOLLOW_UP,
                &moving(vec![number(2), number(3), number(1)])
            ),
            Err(ChecklistRefusal::MovedWithSameText {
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
                Err(ChecklistRefusal::AlreadyHeld {
                    items: vec![HeldItem {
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
    fn every_item_the_follow_up_holds_is_reported() {
        let refusal = move_between(
            DOCUMENT,
            "- [ ] Searches by author\n- [ ] Searches by title\n",
            &moving(vec![number(1), number(4)]),
        );

        let Err(ChecklistRefusal::AlreadyHeld { items }) = refusal else {
            unreachable!("{refusal:?}");
        };
        let pairs: Vec<_> = items
            .iter()
            .map(|pair| (pair.moved.number, pair.held.number))
            .collect();
        assert_eq!(pairs, [(1, 2), (4, 1)]);
    }

    #[test]
    fn a_section_missing_from_either_document_names_that_document() {
        for (source, follow_up, work_item) in [
            (DOCUMENT, "", WorkItemRole::FollowUp),
            ("", FOLLOW_UP, WorkItemRole::Source),
            ("", "", WorkItemRole::Source),
        ] {
            assert_eq!(
                move_between(source, follow_up, &moving(vec![number(9)])),
                Err(ChecklistRefusal::SectionMissing { work_item })
            );
        }
    }

    #[test]
    fn a_refused_move_is_reported_in_the_order_of_the_refusals() {
        let request = |moves, ticks| MoveRequest {
            moves,
            changes: BoxChanges {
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
            Err(ChecklistRefusal::NotFound { .. })
        ));
        assert!(matches!(
            move_between(
                source,
                holding_both,
                &request(twins(), vec![number(3)])
            ),
            Err(ChecklistRefusal::NoBox { .. })
        ));
        assert!(matches!(
            move_between(source, holding_both, &request(twins(), Vec::new())),
            Err(ChecklistRefusal::MovedWithSameText { .. })
        ));
        assert!(matches!(
            move_between(
                source,
                holding_both,
                &request(vec![number(1)], Vec::new())
            ),
            Err(ChecklistRefusal::AlreadyHeld { .. })
        ));
    }
}
