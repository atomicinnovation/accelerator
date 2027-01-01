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

/// An item as it was before the change, by the reference that was given.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct NamedItem {
    pub reference: ItemReference,
    pub text: String,
    pub state: Option<BoxState>,
}

/// An item to move whose text the target section already holds.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct HeldItem {
    pub item: NamedItem,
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
    NoBox(NamedItem),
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
                    item: named(reference, item),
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

fn named(reference: &ItemReference, item: &ChecklistItem) -> NamedItem {
    NamedItem {
        reference: reference.clone(),
        text: item.text.clone(),
        state: item.tick_box.map(|tick_box| tick_box.state),
    }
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
            return Err(ChecklistRefusal::NoBox(named(reference, item)));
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

#[cfg(test)]
mod tests {
    use std::cell::RefCell;

    use corpus::checklists::plain_text;
    use corpus::checklists::SectionCandidate;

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
    /// `- ` as an item, with the lines that follow it two spaces deeper.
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
                    read_line(&mut section.items, line, start);
                }
                start = end;
            }
            if sections[0].items.is_empty() {
                sections.remove(0);
            }
            Ok(Sections::new(sections))
        }
    }

    fn read_line(items: &mut Vec<ChecklistItem>, line: &str, start: usize) {
        let end = start + line.len();
        if let Some(item) = line.strip_prefix("- ") {
            items.push(read_item(item, start, end));
        } else if let (Some(inner), Some(last)) =
            (line.strip_prefix("  "), items.last_mut())
        {
            last.span.end = end;
            if inner.trim_start().starts_with("- ") {
                read_line(&mut last.nested, inner, start + 2);
            } else {
                last.text = plain_text(&format!("{} {inner}", last.text));
            }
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
            nested: Vec::new(),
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

    fn at(reference: &str) -> ItemReference {
        reference
            .parse()
            .unwrap_or_else(|_| unreachable!("{reference} is no reference"))
    }

    fn all(references: &[&str]) -> Vec<ItemReference> {
        references.iter().copied().map(at).collect()
    }

    fn named_item(
        reference: &str,
        text: &str,
        state: Option<BoxState>,
    ) -> NamedItem {
        NamedItem {
            reference: at(reference),
            text: text.to_owned(),
            state,
        }
    }

    fn tick(
        document: &str,
        references: &[&str],
    ) -> Result<String, ChecklistRefusal> {
        mark_items(document, &all(references), BoxState::Ticked, &LineReader)
    }

    fn untick(
        document: &str,
        references: &[&str],
    ) -> Result<String, ChecklistRefusal> {
        mark_items(document, &all(references), BoxState::Unticked, &LineReader)
    }

    fn with_first_ticked() -> String {
        DOCUMENT.replace("[ ] Searches by title", "[x] Searches by title")
    }

    #[test]
    fn unticking_clears_the_box() {
        assert_eq!(
            untick(DOCUMENT, &["search:2"]),
            Ok(DOCUMENT.replace("[x]", "[ ]"))
        );
    }

    #[test]
    fn an_item_without_a_box_is_neither_ticked_nor_unticked() {
        let refusal = Err(ChecklistRefusal::NoBox(named_item(
            "search:3",
            "Has no box",
            None,
        )));

        assert_eq!(tick(DOCUMENT, &["search:1", "search:3"]), refusal);
        assert_eq!(untick(DOCUMENT, &["search:3"]), refusal);
    }

    #[test]
    fn a_box_already_in_the_wanted_state_is_left_alone() {
        let capital = DOCUMENT.replace("[x]", "[X]");

        assert_eq!(tick(&capital, &["search:2"]), Ok(capital.clone()));
        assert_eq!(untick(DOCUMENT, &["search:1"]), Ok(DOCUMENT.to_owned()));
        assert_eq!(
            tick(DOCUMENT, &["search:1", "search:2", "search:1"]),
            Ok(with_first_ticked())
        );
    }

    #[test]
    fn of_several_items_at_fault_the_first_named_is_refused() {
        assert!(matches!(
            tick(DOCUMENT, &["search:1", "search:3", "search:9"]),
            Err(ChecklistRefusal::NoBox(_))
        ));
        assert!(matches!(
            tick(DOCUMENT, &["search:1", "search:9", "search:3"]),
            Err(ChecklistRefusal::NotFound(_))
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
    fn an_index_counts_within_the_section_it_stands_behind() {
        assert_eq!(
            tick(SECTIONS, &["release:1"]),
            Ok(SECTIONS
                .replace("Release\n- [ ] Searches", "Release\n- [x] Searches"))
        );
        assert_eq!(
            tick(SECTIONS, &["search:3"]),
            Err(ChecklistRefusal::NotFound(at("search:3")))
        );
    }

    #[test]
    fn items_of_several_sections_are_ticked_in_one_change() {
        assert_eq!(
            tick(SECTIONS, &["release:1", "search:2", "search/speed:1"]),
            Ok(SECTIONS
                .replace("[ ] Lists", "[x] Lists")
                .replace("[ ] Answers", "[x] Answers")
                .replace("Release\n- [ ]", "Release\n- [x]"))
        );
    }

    #[test]
    fn an_item_named_through_two_references_is_named_once() {
        assert_eq!(
            tick(SECTIONS, &["speed:1", "search/speed:1"]),
            Ok(SECTIONS.replace("[ ] Answers", "[x] Answers"))
        );
        assert_eq!(
            move_between(SECTIONS, FOLLOW_UP, &["speed:1", "search/speed:1"]),
            move_between(SECTIONS, FOLLOW_UP, &["speed:1"])
        );
    }

    #[test]
    fn a_section_that_is_not_there_is_refused_with_those_that_are() {
        assert_eq!(
            tick(SECTIONS, &["speedy:1"]),
            Err(ChecklistRefusal::Section {
                work_item: WorkItemRole::Source,
                reference: section("speedy"),
                problem: SectionProblem::NotFound {
                    known: ["search", "speed", "release"].map(section).to_vec(),
                },
            })
        );
    }

    #[test]
    fn a_reference_that_fits_two_sections_is_refused_with_both() {
        let document = "# One\n## Speed\n- [ ] a\n# Two\n## Speed\n";
        let candidate = |reference, line| SectionCandidate {
            heading: "Speed".to_owned(),
            line,
            reference: Some(section(reference)),
        };

        assert_eq!(
            tick(document, &["speed:1"]),
            Err(ChecklistRefusal::Section {
                work_item: WorkItemRole::Source,
                reference: section("speed"),
                problem: SectionProblem::Ambiguous {
                    candidates: vec![
                        candidate("one/speed", 2),
                        candidate("two/speed", 5),
                    ],
                },
            })
        );
    }

    #[test]
    fn a_document_whose_frontmatter_never_closes_is_unreadable() {
        assert_eq!(
            tick("---\n# Search\n- [ ] a\n", &["search:1"]),
            Err(ChecklistRefusal::Unreadable {
                work_item: WorkItemRole::Source,
                problem: UnreadableDocument::UnclosedFrontmatter,
            })
        );
    }

    fn assert_misplaced(
        document: &str,
        misread: impl Fn(&mut Vec<HeadedSection>),
        heading: Option<&str>,
    ) {
        let reader = MisreadsTheChange {
            misread,
            has_read: RefCell::new(false),
        };
        let change =
            mark_items(document, &[at("search:1")], BoxState::Ticked, &reader);

        assert_eq!(
            change,
            Err(ChecklistRefusal::Misplaced {
                work_item: WorkItemRole::Source,
                heading: heading.map(str::to_owned),
            })
        );
    }

    #[test]
    fn an_item_that_does_not_read_back_as_expected_is_misplaced() {
        let misreadings: [fn(&mut Vec<ChecklistItem>); 5] = [
            |items| items[1].text.push_str("and more"),
            |items| items[1].tick_box = None,
            |items| items[1].span.end += 1,
            |items| {
                items.pop();
            },
            |items| items.push(items[1].clone()),
        ];

        for misread in misreadings {
            assert_misplaced(
                DOCUMENT,
                |sections| misread(&mut sections[0].items),
                Some("Search"),
            );
        }
    }

    #[test]
    fn a_section_that_does_not_read_back_as_expected_is_misplaced() {
        type Misreading = fn(&mut Vec<HeadedSection>);
        let misreadings: [(Misreading, Option<&str>); 9] = [
            (|sections| sections[3].span.end -= 1, Some("Release")),
            (|sections| sections[0].items[0].tick_box = None, None),
            (|sections| sections[4].items[0].tick_box = None, Some("???")),
            (
                |sections| sections.insert(3, sections[2].clone()),
                Some("Release"),
            ),
            (|sections| sections.push(sections[2].clone()), Some("Speed")),
            (
                |sections| {
                    sections.remove(2);
                },
                Some("Speed"),
            ),
            (
                |sections| {
                    sections.pop();
                },
                Some("???"),
            ),
            (
                |sections| sections[3].headings[0].push_str(" it"),
                Some("Release"),
            ),
            (
                |sections| {
                    sections[2].headings.remove(0);
                },
                Some("Speed"),
            ),
        ];

        for (misread, heading) in misreadings {
            assert_misplaced(SECTIONS, misread, heading);
        }
    }

    const NESTED: &str = "\
# Search
- [ ] Sorts
  - [ ] by title
    - [x] in both directions
  - [ ] by author
- [ ] Filters
";

    #[test]
    fn a_nested_item_is_ticked_and_no_box_around_or_in_it() {
        for (reference, text) in [
            ("search:1.1", "by title"),
            ("search:1.2", "by author"),
            ("search:1", "Sorts"),
        ] {
            assert_eq!(
                tick(NESTED, &[reference]),
                Ok(NESTED
                    .replace(&format!("[ ] {text}"), &format!("[x] {text}")))
            );
        }
        assert_eq!(
            tick(NESTED, &["search:1", "search:1.1", "search:1.1.1"]),
            Ok(NESTED
                .replace("[ ] Sorts", "[x] Sorts")
                .replace("[ ] by title", "[x] by title"))
        );
    }

    #[test]
    fn a_nested_item_that_is_not_there_is_not_found() {
        for missing in ["search:1.3", "search:1.2.1", "search:2.1"] {
            assert_eq!(
                tick(NESTED, &["search:1", missing]),
                Err(ChecklistRefusal::NotFound(at(missing)))
            );
        }
    }

    #[test]
    fn a_nested_item_is_not_moved_by_itself() {
        for moves in [
            ["search:1.2"].as_slice(),
            &["search:1", "search:1.2"],
            &["search:2", "search:1.2"],
        ] {
            assert_eq!(
                move_between(NESTED, FOLLOW_UP, moves),
                Err(ChecklistRefusal::NestedMove(at("search:1.2")))
            );
        }
    }

    #[test]
    fn a_nested_item_that_is_lost_or_changed_is_misplaced() {
        let misreadings: [fn(&mut Vec<ChecklistItem>); 5] = [
            |nested| {
                nested.pop();
            },
            |nested| nested[0].text.push_str("and more"),
            |nested| nested[0].nested[0].tick_box = None,
            |nested| nested[0].nested[0].span.start += 1,
            |nested| {
                let deepest = nested[0].nested.remove(0);
                nested.insert(1, deepest);
            },
        ];

        for misread in misreadings {
            assert_misplaced(
                NESTED,
                |sections| misread(&mut sections[0].items[0].nested),
                Some("Search"),
            );
        }
    }

    const FOLLOW_UP: &str = "# Later\n- [ ] Exports the items\nEnd\n";

    fn moved(
        source: &str,
        follow_up: &str,
        references: &[&str],
    ) -> Result<MovedItems, ChecklistRefusal> {
        move_items(
            &WorkItemDocuments {
                source: source.to_owned(),
                follow_up: follow_up.to_owned(),
            },
            &all(references),
            &section("later"),
            &LineReader,
        )
    }

    fn move_between(
        source: &str,
        follow_up: &str,
        references: &[&str],
    ) -> Result<WorkItemDocuments, ChecklistRefusal> {
        moved(source, follow_up, references).map(|moved| moved.after)
    }

    #[test]
    fn a_moved_item_leaves_the_source_and_joins_the_follow_up() {
        assert_eq!(
            move_between(DOCUMENT, FOLLOW_UP, &["search:2"]),
            Ok(WorkItemDocuments {
                source: DOCUMENT
                    .replace("- [x] Lists the\n  matching items\n", ""),
                follow_up: FOLLOW_UP
                    .replace("End", "- [x] Lists the\n  matching items\nEnd"),
            })
        );
    }

    #[test]
    fn nested_items_go_with_the_one_around_them() {
        let moved = "- [ ] Sorts\n  - [ ] by title\n    - [x] in both \
                     directions\n  - [ ] by author\n";

        assert_eq!(
            move_between(NESTED, FOLLOW_UP, &["search:1"]),
            Ok(WorkItemDocuments {
                source: NESTED.replace(moved, ""),
                follow_up: FOLLOW_UP.replace("End", &format!("{moved}End")),
            })
        );
        assert!(move_between(NESTED, FOLLOW_UP, &["search:2"]).is_ok());
    }

    #[test]
    fn the_lines_of_each_moved_item_are_given() {
        assert_eq!(
            moved(DOCUMENT, FOLLOW_UP, &["search:4", "search:2"])
                .map(|moved| moved.items),
            Ok(vec![
                "- [x] Lists the\n  matching items\n".to_owned(),
                "- [ ] Searches by author\n".to_owned(),
            ])
        );
    }

    #[test]
    fn moved_items_keep_the_order_of_the_source() {
        assert_eq!(
            move_between(DOCUMENT, FOLLOW_UP, &["search:4", "search:1"])
                .map(|after| after.follow_up),
            Ok(FOLLOW_UP.replace(
                "End",
                "- [ ] Searches by title\n- [ ] Searches by author\nEnd"
            ))
        );
    }

    #[test]
    fn two_items_with_one_text_are_moved_together() {
        let twins = "- [ ] Same\n- [x] Same\n";

        assert_eq!(
            move_between(
                &format!("# Search\n{twins}- [ ] Other\n"),
                FOLLOW_UP,
                &["search:2", "search:1"]
            ),
            Ok(WorkItemDocuments {
                source: "# Search\n- [ ] Other\n".to_owned(),
                follow_up: FOLLOW_UP.replace("End", &format!("{twins}End")),
            })
        );
    }

    #[test]
    fn a_text_the_follow_up_holds_is_refused_and_compared() {
        for (held, is_same) in [
            ("- [x] Lists the\n  matching items\n", true),
            ("- [x] Lists the\n  matching items", true),
            ("- [x] Lists the\n  matching items\r\n", true),
            ("- [ ] Lists the\n  matching items\n", false),
            ("- [x] Lists the matching items\n", false),
        ] {
            assert_eq!(
                move_between(
                    DOCUMENT,
                    &format!("# Later\n- a\n{held}"),
                    &["search:1", "search:2"]
                ),
                Err(ChecklistRefusal::AlreadyHeld(vec![HeldItem {
                    item: named_item(
                        "search:2",
                        "Lists the matching items",
                        Some(BoxState::Ticked)
                    ),
                    copy: at("later:2"),
                    is_same,
                }])),
                "{held:?}"
            );
        }
    }

    #[test]
    fn every_item_the_follow_up_holds_is_reported() {
        let refusal = move_between(
            DOCUMENT,
            "# Later\n- [ ] Searches by author\n- [ ] Searches by title\n",
            &["search:1", "search:4"],
        );

        let Err(ChecklistRefusal::AlreadyHeld(items)) = refusal else {
            unreachable!("{refusal:?}");
        };
        let pairs: Vec<_> = items
            .into_iter()
            .map(|held| (held.item.reference, held.copy))
            .collect();
        assert_eq!(
            pairs,
            [
                (at("search:1"), at("later:2")),
                (at("search:4"), at("later:1"))
            ]
        );
    }

    #[test]
    fn a_refusal_names_the_work_item_whose_section_it_is_about() {
        let not_found = |work_item, reference, known: &[&str]| {
            Err(ChecklistRefusal::Section {
                work_item,
                reference: section(reference),
                problem: SectionProblem::NotFound {
                    known: known.iter().copied().map(section).collect(),
                },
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
            assert_eq!(move_between(source, follow_up, &["search:1"]), refusal);
        }
    }

    #[test]
    fn a_target_that_fits_two_sections_is_refused_for_the_follow_up() {
        assert!(matches!(
            move_between(DOCUMENT, "# Later\n# Later\n", &["search:1"]),
            Err(ChecklistRefusal::Section {
                work_item: WorkItemRole::FollowUp,
                problem: SectionProblem::Ambiguous { .. },
                ..
            })
        ));
    }

    #[test]
    fn a_move_leaves_every_other_section_as_it_was() {
        let follow_up = "# First\n- [ ] one\n# Later\n- [ ] two\n\
                         ## Deeper\n- [ ] three\n# Last\n- [ ] four\n";

        assert_eq!(
            move_between(SECTIONS, follow_up, &["release:2", "search:2"]),
            Ok(WorkItemDocuments {
                source: SECTIONS
                    .replace("- [ ] Lists the items\n", "")
                    .replace("- [x] Has a changelog entry\n", ""),
                follow_up: follow_up.replace(
                    "- [ ] two\n",
                    "- [ ] two\n- [ ] Lists the items\n- [x] Has a \
                     changelog entry\n"
                ),
            })
        );
    }
}
