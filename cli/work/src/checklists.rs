//! The checklist items of a work item: how a request names one, the changes it
//! makes to their boxes, and their move to a follow-up item.

use std::cmp::Ordering;
use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::ops::Range;

use corpus::checklists::length_without_blank_end;
use corpus::checklists::plain_text;
use corpus::checklists::BoxState;
use corpus::checklists::ChecklistItem;
use corpus::checklists::HeadedSection;
use corpus::checklists::SectionCandidate;
use corpus::checklists::SectionProblem;
use corpus::checklists::SectionReader;
use corpus::checklists::SectionReference;
use corpus::checklists::Sections;
use corpus::checklists::TickBox;
use corpus::checklists::UnreadableDocument;

const fn mark_of(state: BoxState) -> &'static str {
    match state {
        BoxState::Ticked => "x",
        BoxState::Unticked => " ",
    }
}

fn starting_at(item: &ChecklistItem, start: usize) -> ChecklistItem {
    ChecklistItem {
        tick_box: item.tick_box.map(|tick_box| TickBox {
            state_offset: tick_box.state_offset - item.span.start + start,
            ..tick_box
        }),
        span: start..start + item.span.len(),
        ..item.clone()
    }
}

fn is_read_as(found: &ChecklistItem, expected: &ChecklistItem) -> bool {
    found.span == expected.span
        && found.tick_box == expected.tick_box
        && found.text == expected.text
}

/// An item, by the section that holds it and by what tells it from the others
/// there.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ItemReference {
    pub section: SectionReference,
    pub item: ItemNaming,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ItemNaming {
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

/// The items to move to a section of a follow-up item, and the changes to make
/// to those that stay.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct MoveRequest {
    pub moves: Vec<ItemReference>,
    pub target: SectionReference,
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
pub enum SectionName {
    /// The shortest one that names the section alone.
    Reference(SectionReference),
    /// No reference names the section alone. Without a heading, it is the text
    /// above the first one.
    Unreferenced {
        heading: Option<String>,
        line: usize,
    },
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct NumberedItem {
    pub section: SectionName,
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

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum HeadingChange {
    Appears,
    Goes,
    Changes,
}

/// What would not read back as expected after a change.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum MisplacedPart {
    Heading { text: String, change: HeadingChange },
    Item(PlacedItem),
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ChecklistRefusal {
    Unreadable {
        work_item: WorkItemRole,
        problem: UnreadableDocument,
    },
    SectionNotFound {
        work_item: WorkItemRole,
        reference: SectionReference,
        known: Vec<SectionReference>,
    },
    SectionAmbiguous {
        work_item: WorkItemRole,
        reference: SectionReference,
        candidates: Vec<SectionCandidate>,
    },
    /// `items` and `nested_boxes` are how many the section holds.
    NotFound {
        reference: ItemReference,
        items: usize,
        nested_boxes: usize,
    },
    Ambiguous {
        matching: String,
        candidates: Vec<NumberedItem>,
    },
    Changed {
        previewed: NumberedItem,
        now: Option<Box<NumberedItem>>,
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
    /// `nested_boxes` is how many the lists inside the item hold.
    NoBox {
        item: NumberedItem,
        nested_boxes: usize,
    },
    MovedWithSameText {
        first: NumberedItem,
        second: Box<NumberedItem>,
    },
    AlreadyHeld {
        items: Vec<HeldItem>,
    },
    /// `work_item` would not read back as expected after the change.
    Misplaced {
        work_item: WorkItemRole,
        part: Option<MisplacedPart>,
    },
}

impl ChecklistRefusal {
    const fn rank(&self) -> usize {
        match self {
            Self::Unreadable { .. } => 0,
            Self::SectionNotFound { .. } => 1,
            Self::SectionAmbiguous { .. } => 2,
            Self::NotFound { .. } => 3,
            Self::Ambiguous { .. } => 4,
            Self::Changed { .. } | Self::NotAtItsNumber { .. } => 5,
            Self::TickedAndUnticked { .. } | Self::MovedAndMarked { .. } => 6,
            Self::NoBox { .. } => 7,
            Self::MovedWithSameText { .. } => 8,
            Self::AlreadyHeld { .. } => 9,
            Self::Misplaced { .. } => 10,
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
    reader: &dyn SectionReader,
) -> Result<String, ChecklistRefusal> {
    let mut source =
        EditedDocument::read(WorkItemRole::Source, document, reader)?;
    let mut refusals = Vec::new();
    let marks = marks(&source, request, &mut refusals);
    refuse_first(refusals)?;

    source.mark(marks);
    source.read_back(reader)
}

/// Moves the items `request` names out of the source and to the end of the
/// follow-up's target section, and makes its other changes to the source.
///
/// # Errors
///
/// As [`change_checklists`], for either document.
pub fn move_items(
    before: &WorkItemDocuments,
    request: &MoveRequest,
    reader: &dyn SectionReader,
) -> Result<WorkItemDocuments, ChecklistRefusal> {
    let mut source =
        EditedDocument::read(WorkItemRole::Source, &before.source, reader)?;
    let mut follow_up = EditedDocument::read(
        WorkItemRole::FollowUp,
        &before.follow_up,
        reader,
    )?;

    let mut refusals = Vec::new();
    let marks = marks(&source, &request.changes, &mut refusals);
    let moves = moves(&source, &request.moves, &mut refusals);
    refusals.extend(
        moves
            .iter()
            .filter(|place| marks.contains_key(place))
            .map(|place| ChecklistRefusal::MovedAndMarked {
                item: source.item_at(*place).clone(),
            }),
    );
    refusals.extend(moved_with_same_text(&source, &moves));
    let target = follow_up.find(&request.target);
    match &target {
        Ok(target) => {
            refusals.extend(already_held(&source, &moves, &follow_up, *target));
        }
        Err(refusal) => refusals.push(refusal.clone()),
    }
    refuse_first(refusals)?;

    source.mark(marks);
    let taken = source.take_out(&moves);
    follow_up.append(target?, taken);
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

/// The state each named item is to have.
fn marks(
    source: &EditedDocument,
    request: &BoxChanges,
    refusals: &mut Vec<ChecklistRefusal>,
) -> BTreeMap<ItemPlace, BoxState> {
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
        match source.place_of(reference) {
            Ok(place) => {
                let item = source.item_at(place);
                if marks.insert(place, state).is_some_and(|by| by != state) {
                    refusals.push(ChecklistRefusal::TickedAndUnticked {
                        item: item.clone(),
                    });
                }
                if item.state.is_none() {
                    refusals.push(ChecklistRefusal::NoBox {
                        item: item.clone(),
                        nested_boxes: source.edited_at(place).now.nested_boxes,
                    });
                }
            }
            Err(refusal) => refusals.push(refusal),
        }
    }
    marks
}

/// The places of the items to move, in the order of the document.
fn moves(
    source: &EditedDocument,
    references: &[ItemReference],
    refusals: &mut Vec<ChecklistRefusal>,
) -> BTreeSet<ItemPlace> {
    let mut moves = BTreeSet::new();
    for reference in references {
        match source.place_of(reference) {
            Ok(place) => {
                moves.insert(place);
            }
            Err(refusal) => refusals.push(refusal),
        }
    }
    moves
}

fn moved_with_same_text(
    source: &EditedDocument,
    moves: &BTreeSet<ItemPlace>,
) -> Option<ChecklistRefusal> {
    let mut by_text = BTreeMap::new();
    moves
        .iter()
        .map(|place| source.item_at(*place))
        .find_map(|second| {
            by_text.insert(&second.text, second).map(|first| {
                ChecklistRefusal::MovedWithSameText {
                    first: first.clone(),
                    second: Box::new(second.clone()),
                }
            })
        })
}

fn already_held(
    source: &EditedDocument,
    moves: &BTreeSet<ItemPlace>,
    follow_up: &EditedDocument,
    target: usize,
) -> Option<ChecklistRefusal> {
    let mut items = Vec::new();
    for &place in moves {
        let to_move = source.item_at(place);
        for held_place in follow_up.places_in(target) {
            let held = follow_up.item_at(held_place);
            if held.text == to_move.text {
                items.push(HeldItem {
                    moved: to_move.clone(),
                    held: held.clone(),
                    is_same: without_line_ending(source.lines_of(place))
                        == without_line_ending(follow_up.lines_of(held_place)),
                });
            }
        }
    }
    (!items.is_empty()).then_some(ChecklistRefusal::AlreadyHeld { items })
}

/// The index of the one item of `section` that `reference` names.
fn index_of(
    section: &EditedSection,
    reference: &ItemReference,
) -> Result<usize, ChecklistRefusal> {
    let items: Vec<_> =
        section.items.iter().map(|item| &item.before.item).collect();
    let not_found = || ChecklistRefusal::NotFound {
        reference: reference.clone(),
        items: items.len(),
        nested_boxes: section
            .items
            .iter()
            .map(|item| item.now.nested_boxes)
            .sum(),
    };
    match &reference.item {
        ItemNaming::Number(number) => number
            .checked_sub(1)
            .filter(|index| *index < items.len())
            .ok_or_else(not_found),
        ItemNaming::Matching(part) => {
            let part = plain_text(part);
            let candidates =
                indices_where(&items, |item| item.text.contains(&part));
            match candidates.as_slice() {
                [] => Err(not_found()),
                [index] => Ok(*index),
                several => Err(ChecklistRefusal::Ambiguous {
                    matching: part,
                    candidates: chosen(&items, several),
                }),
            }
        }
        ItemNaming::Previewed {
            number,
            text,
            state,
        } => index_of_previewed(
            &items,
            NumberedItem {
                section: section.name.clone(),
                number: *number,
                text: plain_text(text),
                state: *state,
            },
        ),
    }
}

fn index_of_previewed(
    items: &[&NumberedItem],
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
                    candidates: chosen(items, several),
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
                .map(|item| Box::new((*item).clone())),
            previewed,
        }),
    }
}

fn indices_where(
    items: &[&NumberedItem],
    is_meant: impl Fn(&NumberedItem) -> bool,
) -> Vec<usize> {
    items
        .iter()
        .enumerate()
        .filter(|(_, item)| is_meant(item))
        .map(|(index, _)| index)
        .collect()
}

fn chosen(items: &[&NumberedItem], indices: &[usize]) -> Vec<NumberedItem> {
    indices.iter().map(|index| items[*index].clone()).collect()
}

/// A document while its items are edited, and the sections it must read back
/// as once they are.
struct EditedDocument {
    role: WorkItemRole,
    text: String,
    before: Sections,
    sections: Vec<EditedSection>,
}

struct EditedSection {
    name: SectionName,
    headings: Vec<String>,
    span: Range<usize>,
    items: Vec<EditedItem>,
}

struct EditedItem {
    before: PlacedItem,
    now: ChecklistItem,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
struct ItemPlace {
    section: usize,
    item: usize,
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
        reader: &dyn SectionReader,
    ) -> Result<Self, ChecklistRefusal> {
        let before = reader.read(document).map_err(|problem| {
            ChecklistRefusal::Unreadable {
                work_item: role,
                problem,
            }
        })?;
        let sections = before
            .all()
            .iter()
            .enumerate()
            .map(|(index, section)| {
                let name = before.reference_of(index).map_or_else(
                    || SectionName::Unreferenced {
                        heading: section.headings.last().cloned(),
                        line: section.line,
                    },
                    SectionName::Reference,
                );
                EditedSection::of(section, role, name)
            })
            .collect();
        Ok(Self {
            role,
            text: document.to_owned(),
            before,
            sections,
        })
    }

    fn find(
        &self,
        reference: &SectionReference,
    ) -> Result<usize, ChecklistRefusal> {
        self.before.find(reference).map_err(|problem| {
            let (work_item, reference) = (self.role, reference.clone());
            match problem {
                SectionProblem::NotFound { known } => {
                    ChecklistRefusal::SectionNotFound {
                        work_item,
                        reference,
                        known,
                    }
                }
                SectionProblem::Ambiguous { candidates } => {
                    ChecklistRefusal::SectionAmbiguous {
                        work_item,
                        reference,
                        candidates,
                    }
                }
            }
        })
    }

    fn place_of(
        &self,
        reference: &ItemReference,
    ) -> Result<ItemPlace, ChecklistRefusal> {
        let section = self.find(&reference.section)?;
        let item = index_of(&self.sections[section], reference)?;
        Ok(ItemPlace { section, item })
    }

    fn places(&self) -> impl Iterator<Item = ItemPlace> + '_ {
        (0..self.sections.len()).flat_map(|section| self.places_in(section))
    }

    fn places_in(&self, section: usize) -> impl Iterator<Item = ItemPlace> {
        (0..self.sections[section].items.len())
            .map(move |item| ItemPlace { section, item })
    }

    /// The item as it was before any edit.
    fn item_at(&self, place: ItemPlace) -> &NumberedItem {
        &self.edited_at(place).before.item
    }

    fn edited_at(&self, place: ItemPlace) -> &EditedItem {
        &self.sections[place.section].items[place.item]
    }

    fn lines_of(&self, place: ItemPlace) -> &str {
        &self.text[self.edited_at(place).now.span.clone()]
    }

    fn mark(&mut self, marks: BTreeMap<ItemPlace, BoxState>) {
        for (ItemPlace { section, item }, state) in marks {
            let now = &mut self.sections[section].items[item].now;
            if let Some(tick_box) = &mut now.tick_box {
                if tick_box.state != state {
                    tick_box.state = state;
                    let at = tick_box.state_offset;
                    self.text.replace_range(at..=at, mark_of(state));
                }
            }
        }
    }

    fn take_out(&mut self, places: &BTreeSet<ItemPlace>) -> Vec<TakenItem> {
        let mut taken: Vec<_> = places
            .iter()
            .rev()
            .map(|place| self.take_out_one(*place))
            .collect();
        taken.reverse();
        taken
    }

    /// Takes one of the blank lines too when the item stood between two.
    fn take_out_one(&mut self, place: ItemPlace) -> TakenItem {
        let lines = self.lines_of(place).to_owned();
        let item = self.sections[place.section].items.remove(place.item);
        let Range { start, mut end } = item.now.span;
        let line_before = self.text[..start].split_inclusive('\n').next_back();
        let line_after = self.text[end..].split_inclusive('\n').next();
        if let (Some(before), Some(after)) = (line_before, line_after) {
            if is_blank(before) && is_blank(after) {
                end += after.len();
            }
        }
        self.replace(place.section, start..end, "");
        TakenItem { item, lines }
    }

    /// Replaces a part of one section, and moves everything behind that part.
    /// The section has to be named: an end of one is the start of the next.
    fn replace(
        &mut self,
        section: usize,
        replaced: Range<usize>,
        replacement: &str,
    ) {
        self.text.replace_range(replaced.clone(), replacement);
        let end = replaced.start + replacement.len();
        let moved = |at: usize| at - replaced.end + end;
        let affected = self.sections.iter_mut().enumerate().skip(section);
        for (index, affected) in affected {
            if index > section {
                affected.span.start = moved(affected.span.start);
            }
            affected.span.end = moved(affected.span.end);
            for EditedItem { now, .. } in &mut affected.items {
                if now.span.start >= replaced.end {
                    *now = starting_at(now, moved(now.span.start));
                }
            }
        }
    }

    /// Puts `taken` directly after the last item of the section, or a blank
    /// line after its content when it has none.
    fn append(&mut self, section: usize, taken: Vec<TakenItem>) {
        let newline = self.line_ending(section);
        let Gap {
            replaced,
            before,
            after,
        } = self.gap_after_the_last(section, newline);
        let mut added = before;
        let mut items = Vec::new();
        for TakenItem { mut item, lines } in taken {
            item.now = starting_at(&item.now, replaced.start + added.len());
            added.push_str(&lines);
            if !lines.ends_with('\n') {
                added.push_str(newline);
                item.now.span.end += newline.len();
            }
            items.push(item);
        }
        added.push_str(after);
        self.replace(section, replaced, &added);
        self.sections[section].items.extend(items);
    }

    /// The ending of the section's heading, or of the document's first line
    /// when the heading has none. An edit of the frontmatter can leave the
    /// two different.
    fn line_ending(&self, section: usize) -> &'static str {
        let is_ended = |line: &&str| line.ends_with('\n');
        let start = self.sections[section].span.start;
        let heading = self.text[start..].split_inclusive('\n');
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

    fn gap_after_the_last(
        &mut self,
        section: usize,
        newline: &'static str,
    ) -> Gap {
        let items = &mut self.sections[section].items;
        let Some(EditedItem { now: last, .. }) = items.last_mut() else {
            return self.gap_for_the_first(section, newline);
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

    fn gap_for_the_first(&self, section: usize, newline: &'static str) -> Gap {
        let Range { start, end } = self.sections[section].span;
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
        reader: &dyn SectionReader,
    ) -> Result<String, ChecklistRefusal> {
        let misplaced = |part| ChecklistRefusal::Misplaced {
            work_item: self.role,
            part,
        };
        let found = reader.read(&self.text).map_err(|_| misplaced(None))?;
        let found = found.all();
        if let Some(heading) = changed_heading(&self.sections, found) {
            return Err(misplaced(Some(heading)));
        }
        if let Some(place) = self.first_out_of_place(found) {
            let item = self.edited_at(place).before.clone();
            return Err(misplaced(Some(MisplacedPart::Item(item))));
        }
        let is_as_expected =
            self.sections.iter().zip(found).all(|(expected, found)| {
                found.span == expected.span
                    && found.items.len() == expected.items.len()
            });
        if is_as_expected {
            Ok(self.text)
        } else {
            Err(misplaced(None))
        }
    }

    /// The item that was read as part of another, or else the first that was
    /// read differently.
    fn first_out_of_place(&self, found: &[HeadedSection]) -> Option<ItemPlace> {
        let starts: BTreeSet<_> = found
            .iter()
            .flat_map(|section| &section.items)
            .map(|item| item.span.start)
            .collect();
        let is_absorbed = |place: &ItemPlace| {
            !starts.contains(&self.edited_at(*place).now.span.start)
        };
        let is_read_differently = |place: &ItemPlace| {
            !found
                .get(place.section)
                .and_then(|section| section.items.get(place.item))
                .is_some_and(|found| {
                    is_read_as(found, &self.edited_at(*place).now)
                })
        };
        self.places()
            .find(is_absorbed)
            .or_else(|| self.places().find(is_read_differently))
    }
}

impl EditedSection {
    fn of(
        section: &HeadedSection,
        work_item: WorkItemRole,
        name: SectionName,
    ) -> Self {
        let items = section
            .items
            .iter()
            .enumerate()
            .map(|(index, item)| EditedItem {
                before: PlacedItem {
                    work_item,
                    item: NumberedItem {
                        section: name.clone(),
                        number: index + 1,
                        text: item.text.clone(),
                        state: item.tick_box.map(|tick_box| tick_box.state),
                    },
                },
                now: item.clone(),
            })
            .collect();
        Self {
            name,
            headings: section.headings.clone(),
            span: section.span.clone(),
            items,
        }
    }
}

/// The first heading that is not read as expected, by its text or by those
/// above it.
fn changed_heading(
    expected: &[EditedSection],
    found: &[HeadedSection],
) -> Option<MisplacedPart> {
    let expected: Vec<_> =
        expected.iter().map(|section| &section.headings).collect();
    let found: Vec<_> = found.iter().map(|section| &section.headings).collect();
    let is_changed = |index: &usize| expected.get(*index) != found.get(*index);
    let index = (0..expected.len().max(found.len())).find(is_changed)?;
    let (change, headings) = match expected.len().cmp(&found.len()) {
        Ordering::Less => (HeadingChange::Appears, found[index]),
        Ordering::Greater => (HeadingChange::Goes, expected[index]),
        Ordering::Equal => (HeadingChange::Changes, expected[index]),
    };
    Some(MisplacedPart::Heading {
        text: headings.last().cloned().unwrap_or_default(),
        change,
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
# Search
Intro
- [ ] Searches by title
- [x] Lists the\n  matching items
- Has no box
- [ ] Searches by author
Outro
";

    /// Reads each line starting with `#` as a heading, and each starting with
    /// `- ` as an item, with the indented lines that follow it.
    struct LineReader;

    impl SectionReader for LineReader {
        fn read(&self, document: &str) -> Result<Sections, UnreadableDocument> {
            if document.starts_with("---") {
                return Err(UnreadableDocument::UnclosedFrontmatter);
            }
            let mut sections = vec![HeadedSection {
                headings: Vec::new(),
                span: 0..0,
                line: 1,
                items: Vec::new(),
            }];
            let mut above: Vec<(usize, String)> = Vec::new();
            let mut start = 0;
            for (index, line) in document.split_inclusive('\n').enumerate() {
                let end = start + line.len();
                let level = line.chars().take_while(|at| *at == '#').count();
                if level > 0 {
                    above.retain(|(of_above, _)| *of_above < level);
                    above.push((level, line[level..].trim().to_owned()));
                    sections.push(HeadedSection {
                        headings: above
                            .iter()
                            .map(|(_, text)| text.clone())
                            .collect(),
                        span: start..end,
                        line: index + 1,
                        items: Vec::new(),
                    });
                } else if let Some(section) = sections.last_mut() {
                    section.span.end = end;
                    if let Some(item) = line.strip_prefix("- ") {
                        section.items.push(read_item(item, start, end));
                    } else if line.starts_with("  ") {
                        if let Some(last) = section.items.last_mut() {
                            last.text =
                                plain_text(&format!("{} {line}", last.text));
                            last.nested_boxes +=
                                usize::from(line.starts_with("  - ["));
                            last.span.end = end;
                        }
                    }
                }
                start = end;
            }
            if sections[0].items.is_empty() {
                sections.remove(0);
            }
            Ok(Sections::new(sections))
        }
    }

    fn read_item(item: &str, start: usize, end: usize) -> ChecklistItem {
        let state = match item.get(..3) {
            Some("[ ]") => Some(BoxState::Unticked),
            Some("[x]" | "[X]") => Some(BoxState::Ticked),
            _ => None,
        };
        ChecklistItem {
            text: plain_text(state.map_or(item, |_| &item[3..])),
            tick_box: state.map(|state| TickBox {
                state,
                state_offset: start + 3,
            }),
            nested_boxes: 0,
            span: start..end,
        }
    }

    /// Reads the document faithfully once, then as `misread` changes it.
    struct MisreadsTheChange<F> {
        misread: F,
        has_read: RefCell<bool>,
    }

    impl<F: Fn(&mut Vec<HeadedSection>)> SectionReader for MisreadsTheChange<F> {
        fn read(&self, document: &str) -> Result<Sections, UnreadableDocument> {
            let sections = LineReader.read(document)?;
            if self.has_read.replace(true) {
                let mut sections = sections.all().to_vec();
                (self.misread)(&mut sections);
                Ok(Sections::new(sections))
            } else {
                Ok(sections)
            }
        }
    }

    fn section(reference: &str) -> SectionReference {
        reference
            .parse()
            .unwrap_or_else(|_| unreachable!("{reference} is no reference"))
    }

    fn within(reference: &str, item: ItemReference) -> ItemReference {
        ItemReference {
            section: section(reference),
            ..item
        }
    }

    fn number(number: usize) -> ItemReference {
        named(ItemNaming::Number(number))
    }

    fn matching(text: &str) -> ItemReference {
        named(ItemNaming::Matching(text.to_owned()))
    }

    fn previewed(
        number: usize,
        text: &str,
        state: Option<BoxState>,
    ) -> ItemReference {
        named(ItemNaming::Previewed {
            number,
            text: text.to_owned(),
            state,
        })
    }

    fn named(item: ItemNaming) -> ItemReference {
        ItemReference {
            section: section("search"),
            item,
        }
    }

    fn numbered(
        number: usize,
        text: &str,
        state: Option<BoxState>,
    ) -> NumberedItem {
        numbered_in("search", number, text, state)
    }

    fn numbered_in(
        reference: &str,
        number: usize,
        text: &str,
        state: Option<BoxState>,
    ) -> NumberedItem {
        NumberedItem {
            section: SectionName::Reference(section(reference)),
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

    fn all_numbered(
        document: &str,
    ) -> Result<Vec<NumberedItem>, ChecklistRefusal> {
        let document =
            EditedDocument::read(WorkItemRole::Source, document, &LineReader)?;
        Ok(document
            .places()
            .map(|place| document.item_at(place).clone())
            .collect())
    }

    #[test]
    fn items_are_numbered_from_one_with_their_white_space_folded() {
        assert_eq!(
            all_numbered(DOCUMENT),
            Ok(vec![
                numbered(1, "Searches by title", Some(BoxState::Unticked)),
                numbered(2, "Lists the matching items", Some(BoxState::Ticked)),
                numbered(3, "Has no box", None),
                numbered(4, "Searches by author", Some(BoxState::Unticked)),
            ])
        );
    }

    #[test]
    fn a_non_breaking_space_is_not_folded() {
        let document = "# Search\n- [ ] a\u{a0} \tb\n";

        assert_eq!(
            all_numbered(document),
            Ok(vec![numbered(1, "a\u{a0} b", Some(BoxState::Unticked))])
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
                    reference: matching(part),
                    items: 4,
                    nested_boxes: 0,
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
                    reference: number(outside),
                    items: 4,
                    nested_boxes: 0,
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
        let twins = "# Search\n- [ ] Same\n- [ ] Same\n- [ ] Other\n";
        let same =
            |number| vec![previewed(number, "Same", Some(BoxState::Unticked))];

        assert_eq!(
            tick(twins, same(2)),
            Ok("# Search\n- [ ] Same\n- [x] Same\n- [ ] Other\n".to_owned())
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
        for (at, now) in [
            (3, Some(Box::new(numbered(3, "Has no box", None)))),
            (9, None),
        ] {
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
                    now: Some(Box::new(numbered(
                        1,
                        "Searches by title",
                        Some(BoxState::Unticked)
                    ))),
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
            nested_boxes: 0,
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

    const SECTIONS: &str = "\
- [ ] Above every heading
# Search
- [ ] Searches by title
- [ ] Lists the items
## Speed
- [ ] Answers in a second
# Release
- [ ] Searches by title
- [x] Has a changelog entry
# ???
- [ ] Below a heading without a name
";

    #[test]
    fn each_way_of_naming_counts_within_the_section_it_names() {
        for reference in [
            number(1),
            matching("by title"),
            previewed(1, "Searches by title", Some(BoxState::Unticked)),
        ] {
            assert_eq!(
                tick(SECTIONS, vec![within("release", reference.clone())]),
                Ok(SECTIONS.replace(
                    "Release\n- [ ] Searches",
                    "Release\n- [x] Searches"
                )),
                "{reference:?}"
            );
        }
    }

    #[test]
    fn one_request_changes_items_of_several_sections() {
        assert_eq!(
            change(
                SECTIONS,
                vec![number(2), within("search/speed", number(1))],
                vec![within("release", number(2))]
            ),
            Ok(SECTIONS
                .replace("[ ] Lists", "[x] Lists")
                .replace("[ ] Answers", "[x] Answers")
                .replace("[x] Has", "[ ] Has"))
        );
    }

    #[test]
    fn an_item_named_through_two_references_is_named_once() {
        assert_eq!(
            tick(
                SECTIONS,
                vec![
                    within("speed", number(1)),
                    within("search/speed", number(1))
                ]
            ),
            Ok(SECTIONS.replace("[ ] Answers", "[x] Answers"))
        );
    }

    #[test]
    fn an_item_of_another_section_is_not_found() {
        for reference in [number(3), matching("changelog"), matching("Above")] {
            assert_eq!(
                tick(SECTIONS, vec![reference.clone()]),
                Err(ChecklistRefusal::NotFound {
                    reference,
                    items: 2,
                    nested_boxes: 0,
                })
            );
        }
    }

    #[test]
    fn a_refusal_says_that_boxes_stand_where_no_item_is_named() {
        let document = "# Search\n- Group\n  - [ ] Child\n  - [x] Other\n\
                        - [ ] a\n# Empty\n";

        assert_eq!(
            tick(document, vec![number(3)]),
            Err(ChecklistRefusal::NotFound {
                reference: number(3),
                items: 2,
                nested_boxes: 2,
            })
        );
        assert_eq!(
            tick(document, vec![within("empty", number(1))]),
            Err(ChecklistRefusal::NotFound {
                reference: within("empty", number(1)),
                items: 0,
                nested_boxes: 0,
            })
        );
        assert!(matches!(
            tick(document, vec![number(1)]),
            Err(ChecklistRefusal::NoBox {
                nested_boxes: 2,
                ..
            })
        ));
    }

    #[test]
    fn a_previewed_item_that_stands_in_another_section_now_has_changed() {
        let state = Some(BoxState::Ticked);

        assert_eq!(
            untick(
                SECTIONS,
                vec![previewed(2, "Has a changelog entry", state)]
            ),
            Err(ChecklistRefusal::Changed {
                previewed: numbered(2, "Has a changelog entry", state),
                now: Some(Box::new(numbered(
                    2,
                    "Lists the items",
                    Some(BoxState::Unticked)
                ))),
            })
        );
    }

    #[test]
    fn a_section_that_is_not_there_is_refused_with_those_that_are() {
        assert_eq!(
            tick(SECTIONS, vec![within("speedy", number(1))]),
            Err(ChecklistRefusal::SectionNotFound {
                work_item: WorkItemRole::Source,
                reference: section("speedy"),
                known: ["search", "speed", "release"].map(section).to_vec(),
            })
        );
    }

    #[test]
    fn a_reference_that_fits_two_sections_is_refused_with_both() {
        let document = "# One\n## Speed\n- [ ] a\n# Two\n## Speed\n";

        assert_eq!(
            tick(document, vec![within("speed", number(1))]),
            Err(ChecklistRefusal::SectionAmbiguous {
                work_item: WorkItemRole::Source,
                reference: section("speed"),
                candidates: vec![
                    SectionCandidate {
                        reference: section("one/speed"),
                        line: 2,
                    },
                    SectionCandidate {
                        reference: section("two/speed"),
                        line: 5,
                    },
                ],
            })
        );
    }

    #[test]
    fn a_document_whose_frontmatter_never_closes_is_unreadable() {
        assert_eq!(
            tick("---\n# Search\n- [ ] a\n", vec![number(1)]),
            Err(ChecklistRefusal::Unreadable {
                work_item: WorkItemRole::Source,
                problem: UnreadableDocument::UnclosedFrontmatter,
            })
        );
    }

    #[test]
    fn a_problem_with_a_section_ranks_before_one_with_an_item() {
        let document = "# Search\n- a\n# Two\n# Two\n";
        let missing = || within("three", number(1));
        let ambiguous = || within("two", number(1));

        assert!(matches!(
            tick(document, vec![number(9), number(1), ambiguous(), missing()]),
            Err(ChecklistRefusal::SectionNotFound { .. })
        ));
        assert!(matches!(
            tick(document, vec![number(9), number(1), ambiguous()]),
            Err(ChecklistRefusal::SectionAmbiguous { .. })
        ));
    }

    fn misreading(
        document: &str,
        misread: impl Fn(&mut Vec<HeadedSection>),
    ) -> Result<String, ChecklistRefusal> {
        change_checklists(
            document,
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
        part: Option<MisplacedPart>,
    ) -> Result<String, ChecklistRefusal> {
        Err(ChecklistRefusal::Misplaced {
            work_item: WorkItemRole::Source,
            part,
        })
    }

    fn misplaced_item(item: NumberedItem) -> Result<String, ChecklistRefusal> {
        misplaced(Some(MisplacedPart::Item(PlacedItem {
            work_item: WorkItemRole::Source,
            item,
        })))
    }

    fn misplaced_heading(
        text: &str,
        change: HeadingChange,
    ) -> Result<String, ChecklistRefusal> {
        misplaced(Some(MisplacedPart::Heading {
            text: text.to_owned(),
            change,
        }))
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
                misreading(DOCUMENT, |sections| {
                    misread(&mut sections[0].items[1]);
                }),
                misplaced_item(second()),
                "misreading {case}"
            );
        }
    }

    #[test]
    fn an_item_lost_from_the_read_back_is_misplaced() {
        assert_eq!(
            misreading(DOCUMENT, |sections| {
                sections[0].items.pop();
            }),
            misplaced_item(numbered(
                4,
                "Searches by author",
                Some(BoxState::Unticked)
            ))
        );
    }

    #[test]
    fn an_item_that_no_reference_names_is_misplaced_by_its_heading_and_line() {
        for (section, name, text) in [
            (
                0,
                SectionName::Unreferenced {
                    heading: None,
                    line: 1,
                },
                "Above every heading",
            ),
            (
                4,
                SectionName::Unreferenced {
                    heading: Some("???".to_owned()),
                    line: 10,
                },
                "Below a heading without a name",
            ),
        ] {
            assert_eq!(
                misreading(SECTIONS, |sections| {
                    sections[section].items[0].tick_box = None;
                }),
                misplaced_item(NumberedItem {
                    section: name,
                    number: 1,
                    text: text.to_owned(),
                    state: Some(BoxState::Unticked),
                })
            );
        }
    }

    #[test]
    fn a_section_that_does_not_read_back_as_expected_is_misplaced() {
        let misreadings: [fn(&mut Vec<HeadedSection>); 2] = [
            |sections| sections[3].span.end -= 1,
            |sections| {
                let copy = sections[2].items[0].clone();
                sections[2].items.push(copy);
            },
        ];

        for misread in misreadings {
            assert_eq!(misreading(SECTIONS, misread), misplaced(None));
        }
    }

    #[test]
    fn a_heading_that_does_not_read_back_as_expected_is_misplaced() {
        type Misreading = fn(&mut Vec<HeadedSection>);
        let misreadings: [(Misreading, &str, HeadingChange); 5] = [
            (
                |sections| {
                    let mut added = sections[2].clone();
                    added.headings.push("Added".to_owned());
                    added.items.clear();
                    sections.insert(3, added);
                },
                "Added",
                HeadingChange::Appears,
            ),
            (
                |sections| {
                    sections.remove(2);
                },
                "Speed",
                HeadingChange::Goes,
            ),
            (
                |sections| {
                    sections.pop();
                },
                "???",
                HeadingChange::Goes,
            ),
            (
                |sections| sections[3].headings[0].push_str(" it"),
                "Release",
                HeadingChange::Changes,
            ),
            (
                |sections| {
                    sections[2].headings.remove(0);
                },
                "Speed",
                HeadingChange::Changes,
            ),
        ];

        for (misread, text, change) in misreadings {
            assert_eq!(
                misreading(SECTIONS, misread),
                misplaced_heading(text, change)
            );
        }
    }

    #[test]
    fn a_nested_box_may_come_or_go_with_the_item_around_it() {
        assert!(misreading(SECTIONS, |sections| {
            sections[1].items[0].nested_boxes += 1;
        })
        .is_ok());
    }

    const FOLLOW_UP: &str = "# Later\n- [ ] Exports the items\nEnd\n";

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
            target: section("later"),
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
                target: section("later"),
                changes: BoxChanges {
                    ticks: vec![number(4)],
                    unticks: vec![number(2)],
                },
            },
        );

        assert_eq!(
            after.map(|after| after.source),
            Ok("# Search\nIntro\n- [ ] Lists the\n  matching items\n- Has no box\n\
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
                target: section("later"),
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
        let twins = "# Search\n- [ ] Same\n- [x] Same\n- [ ] Other\n";

        assert_eq!(
            move_between(
                twins,
                FOLLOW_UP,
                &moving(vec![number(2), number(3), number(1)])
            ),
            Err(ChecklistRefusal::MovedWithSameText {
                first: numbered(1, "Same", Some(BoxState::Unticked)),
                second: Box::new(numbered(2, "Same", Some(BoxState::Ticked))),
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
                    &format!("# Later\n- a\n{held}"),
                    &moving(vec![number(1), number(2)])
                ),
                Err(ChecklistRefusal::AlreadyHeld {
                    items: vec![HeldItem {
                        moved: numbered(
                            2,
                            "Lists the matching items",
                            Some(BoxState::Ticked)
                        ),
                        held: numbered_in(
                            "later",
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
            "# Later\n- [ ] Searches by author\n- [ ] Searches by title\n",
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
    fn a_refusal_names_the_work_item_whose_section_it_is_about() {
        let not_found = |work_item, reference, known: &[&str]| {
            Err(ChecklistRefusal::SectionNotFound {
                work_item,
                reference: section(reference),
                known: known.iter().copied().map(section).collect(),
            })
        };
        for (source, follow_up, refusal) in [
            (
                DOCUMENT,
                "# Then\n",
                not_found(WorkItemRole::FollowUp, "later", &["then"]),
            ),
            (
                "# Found\n",
                FOLLOW_UP,
                not_found(WorkItemRole::Source, "search", &["found"]),
            ),
            ("", "", not_found(WorkItemRole::Source, "search", &[])),
            (
                DOCUMENT,
                "---\n",
                Err(ChecklistRefusal::Unreadable {
                    work_item: WorkItemRole::FollowUp,
                    problem: UnreadableDocument::UnclosedFrontmatter,
                }),
            ),
        ] {
            assert_eq!(
                move_between(source, follow_up, &moving(vec![number(9)])),
                refusal
            );
        }
    }

    #[test]
    fn a_target_that_fits_two_sections_is_refused_for_the_follow_up() {
        assert!(matches!(
            move_between(
                DOCUMENT,
                "# Later\n# Later\n",
                &moving(vec![number(1)])
            ),
            Err(ChecklistRefusal::SectionAmbiguous {
                work_item: WorkItemRole::FollowUp,
                ..
            })
        ));
    }

    #[test]
    fn a_move_leaves_every_other_section_as_it_was() {
        let follow_up = "# First\n- [ ] one\n# Later\n- [ ] two\n\
                         ## Deeper\n- [ ] three\n# Last\n- [ ] four\n";

        assert_eq!(
            move_between(
                SECTIONS,
                follow_up,
                &MoveRequest {
                    moves: vec![
                        within("release", number(2)),
                        within("search", number(2)),
                    ],
                    target: section("later"),
                    changes: BoxChanges {
                        ticks: vec![within("release", number(1))],
                        unticks: Vec::new(),
                    },
                }
            ),
            Ok(WorkItemDocuments {
                source: SECTIONS
                    .replace("- [ ] Lists the items\n", "")
                    .replace("- [x] Has a changelog entry\n", "")
                    .replace("Release\n- [ ]", "Release\n- [x]"),
                follow_up: follow_up.replace(
                    "- [ ] two\n",
                    "- [ ] two\n- [ ] Lists the items\n- [x] Has a \
                     changelog entry\n"
                ),
            })
        );
    }

    #[test]
    fn a_refused_move_is_reported_in_the_order_of_the_refusals() {
        let request = |moves, ticks| MoveRequest {
            moves,
            target: section("later"),
            changes: BoxChanges {
                ticks,
                unticks: Vec::new(),
            },
        };
        let source = "# Search\n- [ ] Same\n- [ ] Same\n- Has no box\n";
        let holding_both = "# Later\n- [ ] Same\n";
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
