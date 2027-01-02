//! Reads the sections of a document, and the check boxes in each, from its
//! Markdown.

use std::borrow::Cow;
use std::ops::Range;

use corpus::checklists::length_without_blank_end;
use corpus::checklists::plain_text;
use corpus::checklists::BoxState;
use corpus::checklists::ChecklistItem;
use corpus::checklists::HeadedSection;
use corpus::checklists::SectionReader;
use corpus::checklists::Sections;
use corpus::checklists::TickBox;
use corpus::checklists::UnreadableDocument;
use document::markdown::events;
use document::markdown::MarkdownEvent;
use document::markdown::MarkdownTag;

pub struct MarkdownSections;

impl SectionReader for MarkdownSections {
    fn read(&self, document: &str) -> Result<Sections, UnreadableDocument> {
        if let Some(line) = lone_carriage_return(document) {
            return Err(UnreadableDocument::LoneCarriageReturn { line });
        }
        let body = document::split(document)
            .map_err(|_| UnreadableDocument::UnclosedFrontmatter)?
            .body;
        let body_start = document.len() - body.len();
        Ok(Sections::new(Reading::new(document, body_start).finish()))
    }
}

/// The number of the first line that has one.
fn lone_carriage_return(document: &str) -> Option<usize> {
    document
        .split_inclusive('\n')
        .position(|line| {
            line.strip_suffix("\r\n").unwrap_or(line).contains('\r')
        })
        .map(|index| index + 1)
}

/// A document that is read up to some place.
struct Reading<'a> {
    document: &'a str,
    /// The text above the first heading, then the text below each heading that
    /// stands in no list or quotation, up to the current one.
    finished: Vec<HeadedSection>,
    current: HeadedSection,
    /// One for each heading of the current section.
    levels: Vec<u8>,
    /// Those that end further on, the outermost first.
    open_items: Vec<OpenItem>,
}

struct OpenItem {
    range: Range<usize>,
    tick_box: Option<(BoxState, Range<usize>)>,
    first_nested_block: Option<usize>,
    nested: Vec<ChecklistItem>,
}

impl<'a> Reading<'a> {
    fn new(document: &'a str, body_start: usize) -> Self {
        Self {
            document,
            finished: Vec::new(),
            current: section_from(document, body_start, Vec::new()),
            levels: Vec::new(),
            open_items: Vec::new(),
        }
    }

    fn finish(mut self) -> Vec<HeadedSection> {
        let document = self.document;
        let body_start = self.current.span.start;
        let mut open = Vec::new();
        for (event, range) in
            events(&ending_in_a_newline(&document[body_start..]))
        {
            let range = body_start + range.start
                ..(body_start + range.end).min(document.len());
            match event {
                MarkdownEvent::Start(tag) => {
                    self.open(&open, &tag, range);
                    open.push(tag);
                }
                MarkdownEvent::End(_) => {
                    if let Some(tag) = open.pop() {
                        self.close(&open, &tag);
                    }
                }
                leaf => self.read(&open, &leaf, range),
            }
        }
        self.finished.push(self.current);
        if self.finished[0].items.is_empty() {
            self.finished.remove(0);
        }
        self.finished
    }

    fn open(
        &mut self,
        around: &[MarkdownTag],
        tag: &MarkdownTag,
        range: Range<usize>,
    ) {
        match tag {
            MarkdownTag::Heading(level) if around.is_empty() => {
                self.start_section(*level, range.start);
            }
            MarkdownTag::List(_) => self.end_text(range.start),
            MarkdownTag::Item if in_lists(around) => {
                self.open_items.push(OpenItem {
                    range,
                    tick_box: None,
                    first_nested_block: None,
                    nested: Vec::new(),
                });
            }
            _ => {}
        }
    }

    fn read(
        &mut self,
        around: &[MarkdownTag],
        leaf: &MarkdownEvent,
        range: Range<usize>,
    ) {
        match (around, leaf) {
            ([MarkdownTag::Heading(_), ..], leaf) => {
                if let Some(heading) = self.current.headings.last_mut() {
                    heading.push_str(visible_text(leaf));
                }
            }
            (
                [lists @ .., MarkdownTag::Paragraph] | lists,
                MarkdownEvent::TaskListMarker(ticked),
            ) if in_lists(lists) => {
                let state = if *ticked {
                    BoxState::Ticked
                } else {
                    BoxState::Unticked
                };
                if let Some(item) = self.open_items.last_mut() {
                    item.tick_box = Some((state, range));
                }
            }
            (_, MarkdownEvent::CodeBlock { .. }) => self.end_text(range.start),
            _ => {}
        }
    }

    fn close(&mut self, around: &[MarkdownTag], tag: &MarkdownTag) {
        match tag {
            MarkdownTag::Heading(_) if around.is_empty() => {
                if let Some(heading) = self.current.headings.last_mut() {
                    *heading = plain_text(heading);
                }
            }
            MarkdownTag::Item if in_lists(around) => self.close_item(),
            _ => {}
        }
    }

    fn start_section(&mut self, level: u8, start: usize) {
        let start = line_start(self.document, start);
        self.levels.retain(|above| *above < level);
        let mut headings = self.current.headings[..self.levels.len()].to_vec();
        headings.push(String::new());
        self.levels.push(level);
        let next = section_from(self.document, start, headings);
        let mut ended = std::mem::replace(&mut self.current, next);
        ended.span.end = start;
        self.finished.push(ended);
    }

    /// The text of an item ends where a list or a code block in it starts.
    fn end_text(&mut self, start: usize) {
        if let Some(item) = self.open_items.last_mut() {
            item.first_nested_block.get_or_insert(start);
        }
    }

    fn close_item(&mut self) {
        let Some(item) = self.open_items.pop() else {
            return;
        };
        let range = item.range.clone();
        let parent = self.open_items.last_mut().map(|open| &mut open.nested);
        let span = if parent.is_some() {
            without_white_space(self.document, range)
        } else {
            whole_lines(self.document, range)
        };
        let siblings = parent.unwrap_or(&mut self.current.items);
        siblings.push(item.read(self.document, span));
    }
}

fn section_from(
    document: &str,
    start: usize,
    headings: Vec<String>,
) -> HeadedSection {
    HeadedSection {
        headings,
        span: start..document.len(),
        line: document[..start].matches('\n').count() + 1,
        items: Vec::new(),
    }
}

/// Whether nothing but lists and their items is open, as around an item that
/// counts.
fn in_lists(open: &[MarkdownTag]) -> bool {
    open.iter()
        .all(|tag| matches!(tag, MarkdownTag::List(_) | MarkdownTag::Item))
}

/// What a reader sees of a part of a heading.
fn visible_text(part: &MarkdownEvent) -> &str {
    match part {
        MarkdownEvent::Text(text) | MarkdownEvent::Code(text) => text,
        MarkdownEvent::SoftBreak | MarkdownEvent::HardBreak => " ",
        _ => "",
    }
}

impl OpenItem {
    fn read(self, document: &str, span: Range<usize>) -> ChecklistItem {
        let text_start = self.tick_box.as_ref().map_or_else(
            || span.start + marker_length(&document[span.clone()]),
            |(_, range)| range.end,
        );
        let text_end = self
            .first_nested_block
            .unwrap_or(span.end)
            .clamp(text_start, span.end);
        ChecklistItem {
            text: plain_text(&document[text_start..text_end]),
            tick_box: self.tick_box.map(|(state, range)| TickBox {
                state,
                state_offset: range.end - 2,
            }),
            nested: self.nested,
            span,
        }
    }
}

/// Without the blank lines that end it.
fn whole_lines(document: &str, range: Range<usize>) -> Range<usize> {
    let start = line_start(document, range.start);
    start..start + length_without_blank_end(&document[start..range.end])
}

fn without_white_space(document: &str, range: Range<usize>) -> Range<usize> {
    let text = document[range.clone()].trim_ascii_start();
    let start = range.end - text.len();
    start..start + text.trim_ascii_end().len()
}

/// A `- [ ]` that ends the input without a newline is not read as a box.
fn ending_in_a_newline(body: &str) -> Cow<'_, str> {
    if body.ends_with('\n') {
        Cow::Borrowed(body)
    } else {
        Cow::Owned(format!("{body}\n"))
    }
}

fn line_start(document: &str, at: usize) -> usize {
    document[..at].rfind('\n').map_or(0, |newline| newline + 1)
}

fn marker_length(item: &str) -> usize {
    let marker = item
        .trim_start_matches([' ', '\t'])
        .trim_start_matches(|digit: char| digit.is_ascii_digit());
    item.len() - marker.len() + 1
}
