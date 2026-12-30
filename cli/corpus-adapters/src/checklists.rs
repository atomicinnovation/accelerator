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
    items: Vec<TopLevelItem>,
}

struct TopLevelItem {
    range: Range<usize>,
    tick_box: Option<(BoxState, Range<usize>)>,
    nested_boxes: usize,
    first_nested_block: Option<usize>,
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
                    open.pop();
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
        match (open, tag) {
            ([], MarkdownTag::Heading(level)) => self.headed.push((
                Heading {
                    level: *level,
                    text: String::new(),
                },
                Region {
                    start: line_start(document, range.start),
                    ..Region::default()
                },
            )),
            ([MarkdownTag::List(_)], MarkdownTag::Item) => {
                self.region().items.push(TopLevelItem {
                    range: line_start(document, range.start)..range.end,
                    tick_box: None,
                    nested_boxes: 0,
                    first_nested_block: None,
                });
            }
            (
                [MarkdownTag::List(_), MarkdownTag::Item, ..],
                MarkdownTag::List(_),
            ) => self.region().nest(range.start),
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
            (_, MarkdownEvent::TaskListMarker(ticked)) => {
                self.region().read_box(open, ticked, range);
            }
            (
                [MarkdownTag::List(_), MarkdownTag::Item, ..],
                MarkdownEvent::CodeBlock { .. },
            ) => self.region().nest(range.start),
            _ => {}
        }
    }

    fn region(&mut self) -> &mut Region {
        self.headed
            .last_mut()
            .map_or(&mut self.above_the_first_heading, |(_, region)| region)
    }

    fn sections(&self, document: &str) -> Vec<HeadedSection> {
        let mut ends = self
            .headed
            .iter()
            .map(|(_, region)| region.start)
            .chain([document.len()]);
        let mut end = || ends.next().unwrap_or(document.len());
        let preamble =
            self.above_the_first_heading
                .section(document, Vec::new(), end());
        let mut path: Vec<&Heading> = Vec::new();
        let headed = self.headed.iter().map(|(heading, region)| {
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

/// What a reader sees of a part of a heading.
fn visible_text(part: &MarkdownEvent) -> &str {
    match part {
        MarkdownEvent::Text(text) | MarkdownEvent::Code(text) => text,
        MarkdownEvent::SoftBreak | MarkdownEvent::HardBreak => " ",
        _ => "",
    }
}

impl Region {
    fn nest(&mut self, start: usize) {
        if let Some(item) = self.items.last_mut() {
            item.first_nested_block.get_or_insert(start);
        }
    }

    fn read_box(
        &mut self,
        open: &[MarkdownTag],
        ticked: bool,
        range: Range<usize>,
    ) {
        let Some(item) = self
            .items
            .last_mut()
            .filter(|_| !open.contains(&MarkdownTag::BlockQuote))
        else {
            return;
        };
        let is_the_items_own = matches!(
            open,
            [MarkdownTag::List(_), MarkdownTag::Item]
                | [
                    MarkdownTag::List(_),
                    MarkdownTag::Item,
                    MarkdownTag::Paragraph
                ]
        );
        if is_the_items_own {
            let state = if ticked {
                BoxState::Ticked
            } else {
                BoxState::Unticked
            };
            item.tick_box = Some((state, range));
        } else {
            item.nested_boxes += 1;
        }
    }

    fn section(
        &self,
        document: &str,
        headings: Vec<String>,
        end: usize,
    ) -> HeadedSection {
        HeadedSection {
            headings,
            span: self.start..end,
            line: document[..self.start].matches('\n').count() + 1,
            items: self.items.iter().map(|item| item.read(document)).collect(),
        }
    }
}

impl TopLevelItem {
    fn read(&self, document: &str) -> ChecklistItem {
        let span = self.range.start
            ..self.range.start
                + length_without_blank_end(&document[self.range.clone()]);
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
            tick_box: self.tick_box.as_ref().map(|(state, range)| TickBox {
                state: *state,
                state_offset: range.end - 2,
            }),
            nested_boxes: self.nested_boxes,
            span,
        }
    }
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
