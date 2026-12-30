//! Reads a work item's acceptance criteria from its Markdown.

use std::borrow::Cow;
use std::ops::Range;

use document::markdown::events;
use document::markdown::MarkdownEvent;
use document::markdown::MarkdownTag;
use work::criteria::BoxState;
use work::criteria::CriteriaReader;
use work::criteria::CriteriaSection;
use work::criteria::Criterion;
use work::criteria::TickBox;

const SECTION_LEVEL: u8 = 2;
const SECTION_HEADING: &str = "Acceptance Criteria";

/// A document whose frontmatter never closes has no section.
pub struct MarkdownCriteria;

impl CriteriaReader for MarkdownCriteria {
    fn read(&self, document: &str) -> Option<CriteriaSection> {
        let body = document::split(document).ok()?.body;
        let outline = Outline::of(&body);
        let span = outline.section()?;
        let criteria = outline
            .items
            .iter()
            .filter(|item| span.contains(&item.range.start))
            .map(|item| item.criterion(&body))
            .collect();
        let section = CriteriaSection { span, criteria };
        Some(shifted(section, document.len() - body.len()))
    }
}

fn shifted(section: CriteriaSection, by: usize) -> CriteriaSection {
    let shift = |span: Range<usize>| span.start + by..span.end + by;
    CriteriaSection {
        span: shift(section.span),
        criteria: section
            .criteria
            .into_iter()
            .map(|criterion| Criterion {
                text: criterion.text,
                tick_box: criterion.tick_box.map(|tick_box| TickBox {
                    state_offset: tick_box.state_offset + by,
                    ..tick_box
                }),
                span: shift(criterion.span),
            })
            .collect(),
    }
}

/// The headings and list items that stand in no list or quotation, in
/// document order.
struct Outline {
    headings: Vec<Heading>,
    items: Vec<TopLevelItem>,
    end: usize,
}

struct Heading {
    level: u8,
    text: String,
    line_start: usize,
}

struct TopLevelItem {
    range: Range<usize>,
    tick_box: Option<(BoxState, Range<usize>)>,
    first_nested_block: Option<usize>,
}

impl Outline {
    fn of(body: &str) -> Self {
        let mut outline = Self {
            headings: Vec::new(),
            items: Vec::new(),
            end: body.len(),
        };
        let mut open = Vec::new();
        for (event, range) in events(&ending_in_a_newline(body)) {
            let range = range.start..range.end.min(body.len());
            match event {
                MarkdownEvent::Start(tag) => {
                    outline.open(body, &open, &tag, range);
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
        body: &str,
        open: &[MarkdownTag],
        tag: &MarkdownTag,
        range: Range<usize>,
    ) {
        match (open, tag) {
            ([], MarkdownTag::Heading(level)) => self.headings.push(Heading {
                level: *level,
                text: String::new(),
                line_start: line_start(body, range.start),
            }),
            ([MarkdownTag::List(_)], MarkdownTag::Item) => {
                self.items.push(TopLevelItem {
                    range: line_start(body, range.start)..range.end,
                    tick_box: None,
                    first_nested_block: None,
                });
            }
            (
                [MarkdownTag::List(_), MarkdownTag::Item, ..],
                MarkdownTag::List(_),
            ) => self.nest(range.start),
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
            (
                [MarkdownTag::Heading(_), ..],
                MarkdownEvent::Text(text) | MarkdownEvent::Code(text),
            ) => {
                if let Some(heading) = self.headings.last_mut() {
                    heading.text.push_str(&text);
                }
            }
            (
                [MarkdownTag::List(_), MarkdownTag::Item]
                | [MarkdownTag::List(_), MarkdownTag::Item, MarkdownTag::Paragraph],
                MarkdownEvent::TaskListMarker(ticked),
            ) => {
                let state = if ticked {
                    BoxState::Ticked
                } else {
                    BoxState::Unticked
                };
                if let Some(item) = self.items.last_mut() {
                    item.tick_box = Some((state, range));
                }
            }
            (
                [MarkdownTag::List(_), MarkdownTag::Item, ..],
                MarkdownEvent::CodeBlock { .. },
            ) => self.nest(range.start),
            _ => {}
        }
    }

    fn nest(&mut self, start: usize) {
        if let Some(item) = self.items.last_mut() {
            item.first_nested_block.get_or_insert(start);
        }
    }

    fn section(&self) -> Option<Range<usize>> {
        let mut headings = self.headings.iter().skip_while(|heading| {
            heading.level != SECTION_LEVEL
                || heading.text.trim() != SECTION_HEADING
        });
        let start = headings.next()?.line_start;
        let end = headings
            .find(|heading| heading.level <= SECTION_LEVEL)
            .map_or(self.end, |heading| heading.line_start);
        Some(start..end)
    }
}

impl TopLevelItem {
    fn criterion(&self, body: &str) -> Criterion {
        let span = self.range.start
            ..self.range.start
                + length_without_blank_end(&body[self.range.clone()]);
        let text_start = self.tick_box.as_ref().map_or_else(
            || span.start + marker_length(&body[span.clone()]),
            |(_, range)| range.end,
        );
        let text_end = self
            .first_nested_block
            .unwrap_or(span.end)
            .clamp(text_start, span.end);
        Criterion {
            text: body[text_start..text_end].to_owned(),
            tick_box: self.tick_box.as_ref().map(|(state, range)| TickBox {
                state: *state,
                state_offset: range.start + 1,
            }),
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

fn line_start(body: &str, at: usize) -> usize {
    body[..at].rfind('\n').map_or(0, |newline| newline + 1)
}

fn marker_length(item: &str) -> usize {
    let marker = item
        .trim_start_matches([' ', '\t'])
        .trim_start_matches(|digit: char| digit.is_ascii_digit());
    item.len() - marker.len() + 1
}

fn length_without_blank_end(item: &str) -> usize {
    item.split_inclusive('\n')
        .scan(0, |end, line| {
            *end += line.len();
            Some((*end, line))
        })
        .filter(|(_, line)| !line.trim_ascii().is_empty())
        .last()
        .map_or(0, |(end, _)| end)
}
