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
        Ok(Sections::new(
            Outline::of(document, body_start).sections(document),
        ))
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

/// The text above the first heading, then the text below each heading that
/// stands in no list or quotation.
struct Outline {
    above_the_first_heading: Region,
    headed: Vec<(Heading, Region)>,
}

struct Heading {
    level: u8,
    text: String,
}

#[derive(Default)]
struct Region {
    start: usize,
    items: Vec<ChecklistItem>,
    /// Those that are not read to their end yet, the outermost first.
    open_items: Vec<OpenItem>,
}

struct OpenItem {
    range: Range<usize>,
    tick_box: Option<(BoxState, Range<usize>)>,
    first_nested_block: Option<usize>,
    nested: Vec<ChecklistItem>,
}

impl Outline {
    fn of(document: &str, body_start: usize) -> Self {
        let mut outline = Self {
            above_the_first_heading: Region {
                start: body_start,
                ..Region::default()
            },
            headed: Vec::new(),
        };
        let mut open = Vec::new();
        for (event, range) in
            events(&ending_in_a_newline(&document[body_start..]))
        {
            let range = body_start + range.start
                ..(body_start + range.end).min(document.len());
            match event {
                MarkdownEvent::Start(tag) => {
                    outline.open(document, &open, &tag, range);
                    open.push(tag);
                }
                MarkdownEvent::End(_) => {
                    let closed = open.pop();
                    if closed == Some(MarkdownTag::Item) && in_lists(&open) {
                        outline.region().close_item(document);
                    }
                }
                leaf => outline.read(&open, leaf, range),
            }
        }
        outline
    }

    fn open(
        &mut self,
        document: &str,
        open: &[MarkdownTag],
        tag: &MarkdownTag,
        range: Range<usize>,
    ) {
        match tag {
            MarkdownTag::Heading(level) if open.is_empty() => {
                self.headed.push((
                    Heading {
                        level: *level,
                        text: String::new(),
                    },
                    Region {
                        start: line_start(document, range.start),
                        ..Region::default()
                    },
                ));
            }
            MarkdownTag::List(_) => self.region().open_block(range.start),
            MarkdownTag::Item if in_lists(open) => {
                self.region().open_items.push(OpenItem {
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
        open: &[MarkdownTag],
        leaf: MarkdownEvent,
        range: Range<usize>,
    ) {
        match (open, leaf) {
            ([MarkdownTag::Heading(_), ..], leaf) => {
                if let Some((heading, _)) = self.headed.last_mut() {
                    heading.text.push_str(visible_text(&leaf));
                }
            }
            (
                [around @ .., MarkdownTag::Paragraph] | around,
                MarkdownEvent::TaskListMarker(ticked),
            ) if in_lists(around) => self.region().read_box(ticked, range),
            (_, MarkdownEvent::CodeBlock { .. }) => {
                self.region().open_block(range.start);
            }
            _ => {}
        }
    }

    fn region(&mut self) -> &mut Region {
        self.headed
            .last_mut()
            .map_or(&mut self.above_the_first_heading, |(_, region)| region)
    }

    fn sections(self, document: &str) -> Vec<HeadedSection> {
        let mut ends = self
            .headed
            .iter()
            .map(|(_, region)| region.start)
            .chain([document.len()])
            .collect::<Vec<_>>()
            .into_iter();
        let mut end = || ends.next().unwrap_or(document.len());
        let preamble =
            self.above_the_first_heading
                .section(document, Vec::new(), end());
        let mut path: Vec<Heading> = Vec::new();
        let headed = self.headed.into_iter().map(|(heading, region)| {
            path.retain(|above| above.level < heading.level);
            path.push(heading);
            let texts = path.iter().map(|at| plain_text(&at.text)).collect();
            region.section(document, texts, end())
        });
        Some(preamble)
            .filter(|preamble| !preamble.items.is_empty())
            .into_iter()
            .chain(headed)
            .collect()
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

impl Region {
    /// A list or a code block, which ends the text of the item around it.
    fn open_block(&mut self, start: usize) {
        if let Some(item) = self.open_items.last_mut() {
            item.first_nested_block.get_or_insert(start);
        }
    }

    fn read_box(&mut self, ticked: bool, range: Range<usize>) {
        let state = if ticked {
            BoxState::Ticked
        } else {
            BoxState::Unticked
        };
        if let Some(item) = self.open_items.last_mut() {
            item.tick_box = Some((state, range));
        }
    }

    fn close_item(&mut self, document: &str) {
        let Some(item) = self.open_items.pop() else {
            return;
        };
        let parent = self.open_items.last_mut().map(|open| &mut open.nested);
        let span = if parent.is_some() {
            without_white_space(document, item.range.clone())
        } else {
            whole_lines(document, item.range.clone())
        };
        let siblings = parent.unwrap_or(&mut self.items);
        siblings.push(item.read(document, span));
    }

    fn section(
        self,
        document: &str,
        headings: Vec<String>,
        end: usize,
    ) -> HeadedSection {
        HeadedSection {
            headings,
            span: self.start..end,
            line: document[..self.start].matches('\n').count() + 1,
            items: self.items,
        }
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
