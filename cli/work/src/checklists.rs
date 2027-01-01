//! The changes to the checklist items of a work item: their boxes, and their
//! move to a follow-up item.

use std::collections::BTreeMap;
use std::ops::Range;

use corpus::checklists::length_without_blank_end;
use corpus::checklists::BoxState;
use corpus::checklists::ChecklistItem;
use corpus::checklists::HeadedSection;
use corpus::checklists::ItemIndex;
use corpus::checklists::ItemReference;
use corpus::checklists::SectionProblem;
use corpus::checklists::SectionReader;
use corpus::checklists::SectionReference;
use corpus::checklists::Sections;
use corpus::checklists::TickBox;
use corpus::checklists::UnreadableDocument;

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct WorkItemDocuments {
    pub source: String,
    pub follow_up: String,
}

/// `items` holds the lines of each moved item, in the order of the source.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct MovedItems {
    pub after: WorkItemDocuments,
    pub items: Vec<String>,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum WorkItemRole {
    Source,
    FollowUp,
}

/// An item to move whose text the target section already holds.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct HeldItem {
    pub item: ItemReference,
    pub text: String,
    pub copy: ItemReference,
    /// Whether the two are the same in every line and in the box.
    pub is_same: bool,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ChecklistRefusal {
    Unreadable {
        work_item: WorkItemRole,
        problem: UnreadableDocument,
    },
    Section {
        work_item: WorkItemRole,
        reference: SectionReference,
        problem: SectionProblem,
    },
    NotFound(ItemReference),
    NoBox(ItemReference),
    /// A move takes an item only with those around it.
    NestedMove(ItemReference),
    AlreadyHeld(Vec<HeldItem>),
    /// A section of `work_item` would not read back as expected after the
    /// change. Without a heading, it is the text above the first one.
    Misplaced {
        work_item: WorkItemRole,
        heading: Option<String>,
    },
}

/// Gives the box of each of `items` the state `state`, changing nothing else.
///
/// # Errors
///
/// The first [`ChecklistRefusal`] met, looking at the items in their order.
pub fn mark_items(
    document: &str,
    items: &[ItemReference],
    state: BoxState,
    reader: &dyn SectionReader,
) -> Result<String, ChecklistRefusal> {
    let mut source =
        EditedDocument::read(WorkItemRole::Source, document, reader)?;
    for item in items {
        source.mark(item, state)?;
    }
    source.read_back(reader)
}

/// Moves `items` out of the source and to the end of the follow-up's `target`.
///
/// # Errors
///
/// As [`mark_items`], for either document.
pub fn move_items(
    before: &WorkItemDocuments,
    items: &[ItemReference],
    target: &SectionReference,
    reader: &dyn SectionReader,
) -> Result<MovedItems, ChecklistRefusal> {
    let mut source =
        EditedDocument::read(WorkItemRole::Source, &before.source, reader)?;
    let mut follow_up = EditedDocument::read(
        WorkItemRole::FollowUp,
        &before.follow_up,
        reader,
    )?;

    let mut moves = BTreeMap::new();
    for item in items {
        moves.insert(source.place_of(item)?, item);
    }
    let target_index = follow_up.find(target)?;
    let held = held_items(&source, &moves, &follow_up, target, target_index);
    if !held.is_empty() {
        return Err(ChecklistRefusal::AlreadyHeld(held));
    }

    let taken = source.take_out(moves.into_keys());
    let items = taken.iter().map(|taken| taken.lines.clone()).collect();
    follow_up.append(target_index, taken);
    Ok(MovedItems {
        after: WorkItemDocuments {
            source: source.read_back(reader)?,
            follow_up: follow_up.read_back(reader)?,
        },
        items,
    })
}

fn held_items(
    source: &EditedDocument,
    moves: &BTreeMap<ItemPlace, &ItemReference>,
    follow_up: &EditedDocument,
    target: &SectionReference,
    target_index: usize,
) -> Vec<HeldItem> {
    let mut held = Vec::new();
    for (place, reference) in moves {
        let item = source.item_at(*place);
        let copies = follow_up.sections[target_index].items.iter();
        for (index, copy) in copies.enumerate() {
            if copy.text == item.text {
                held.push(HeldItem {
                    item: (*reference).clone(),
                    text: item.text.clone(),
                    copy: ItemReference {
                        section: target.clone(),
                        index: ItemIndex(vec![index + 1]),
                    },
                    is_same: without_line_ending(source.lines_of(item))
                        == without_line_ending(follow_up.lines_of(copy)),
                });
            }
        }
    }
    held
}

fn item_within<'a>(
    items: &'a mut [ChecklistItem],
    index: &[usize],
) -> Option<&'a mut ChecklistItem> {
    let (number, inside) = index.split_first()?;
    let item = items.get_mut(number.checked_sub(1)?)?;
    if inside.is_empty() {
        Some(item)
    } else {
        item_within(&mut item.nested, inside)
    }
}

fn starting_at(item: &ChecklistItem, start: usize) -> ChecklistItem {
    let moved = |at: usize| at - item.span.start + start;
    ChecklistItem {
        text: item.text.clone(),
        tick_box: item.tick_box.map(|tick_box| TickBox {
            state_offset: moved(tick_box.state_offset),
            ..tick_box
        }),
        nested: item
            .nested
            .iter()
            .map(|inner| starting_at(inner, moved(inner.span.start)))
            .collect(),
        span: start..moved(item.span.end),
    }
}

/// A document while its items are edited, and the sections it must read back
/// as once they are.
struct EditedDocument {
    role: WorkItemRole,
    text: String,
    before: Sections,
    sections: Vec<HeadedSection>,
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
    item: ChecklistItem,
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
        Ok(Self {
            role,
            text: document.to_owned(),
            sections: before.all().to_vec(),
            before,
        })
    }

    fn find(
        &self,
        reference: &SectionReference,
    ) -> Result<usize, ChecklistRefusal> {
        self.before.find(reference).map_err(|problem| {
            ChecklistRefusal::Section {
                work_item: self.role,
                reference: reference.clone(),
                problem,
            }
        })
    }

    fn place_of(
        &self,
        reference: &ItemReference,
    ) -> Result<ItemPlace, ChecklistRefusal> {
        let [number] = reference.index.0[..] else {
            return Err(ChecklistRefusal::NestedMove(reference.clone()));
        };
        let section = self.find(&reference.section)?;
        number
            .checked_sub(1)
            .filter(|index| *index < self.sections[section].items.len())
            .map(|item| ItemPlace { section, item })
            .ok_or_else(|| ChecklistRefusal::NotFound(reference.clone()))
    }

    fn item_at(&self, place: ItemPlace) -> &ChecklistItem {
        &self.sections[place.section].items[place.item]
    }

    fn lines_of(&self, item: &ChecklistItem) -> &str {
        &self.text[item.span.clone()]
    }

    fn mark(
        &mut self,
        reference: &ItemReference,
        state: BoxState,
    ) -> Result<(), ChecklistRefusal> {
        let section = self.find(&reference.section)?;
        let items = &mut self.sections[section].items;
        let Some(item) = item_within(items, &reference.index.0) else {
            return Err(ChecklistRefusal::NotFound(reference.clone()));
        };
        let Some(tick_box) = &mut item.tick_box else {
            return Err(ChecklistRefusal::NoBox(reference.clone()));
        };
        if tick_box.state != state {
            tick_box.state = state;
            let at = tick_box.state_offset;
            let mark = match state {
                BoxState::Ticked => "x",
                BoxState::Unticked => " ",
            };
            self.text.replace_range(at..=at, mark);
        }
        Ok(())
    }

    fn take_out(
        &mut self,
        places: impl DoubleEndedIterator<Item = ItemPlace>,
    ) -> Vec<TakenItem> {
        let mut taken: Vec<_> =
            places.rev().map(|place| self.take_out_one(place)).collect();
        taken.reverse();
        taken
    }

    /// Takes one of the blank lines too when the item stood between two.
    fn take_out_one(&mut self, place: ItemPlace) -> TakenItem {
        let item = self.sections[place.section].items.remove(place.item);
        let lines = self.lines_of(&item).to_owned();
        let Range { start, mut end } = item.span;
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
            for item in &mut affected.items {
                if item.span.start >= replaced.end {
                    *item = starting_at(item, moved(item.span.start));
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
        for TakenItem { item, lines } in taken {
            let mut item = starting_at(&item, replaced.start + added.len());
            added.push_str(&lines);
            if !lines.ends_with('\n') {
                added.push_str(newline);
                item.span.end += newline.len();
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
        let Some(last) = self.sections[section].items.last_mut() else {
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
        let found = reader.read(&self.text);
        let found = found.as_ref().map_or(&[][..], Sections::all);
        let is_misplaced = |index: &usize| {
            !matches!(
                (found.get(*index), self.sections.get(*index)),
                (Some(found), Some(expected)) if is_read_as(found, expected)
            )
        };
        let count = found.len().max(self.sections.len());
        let Some(index) = (0..count).find(is_misplaced) else {
            return Ok(self.text);
        };
        let section = self.sections.get(index).or_else(|| found.get(index));
        Err(ChecklistRefusal::Misplaced {
            work_item: self.role,
            heading: section
                .and_then(|section| section.headings.last().cloned()),
        })
    }
}

fn is_read_as(found: &HeadedSection, expected: &HeadedSection) -> bool {
    (&found.headings, &found.span, &found.items)
        == (&expected.headings, &expected.span, &expected.items)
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
