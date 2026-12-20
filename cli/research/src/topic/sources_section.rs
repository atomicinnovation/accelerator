//! A document body's `## Sources` section: its cited sources, each with its
//! tier text and metadata, the lines it could not read, and the span of lines
//! it occupies, by which the body can be cut around it.

mod lines;
pub mod tier_text;

use crate::topic::sources_section::lines::Line;
use crate::topic::sources_section::tier_text::TierText;

const SOURCES_HEADING: &str = "## Sources";
const CLOSING_HEADINGS: [&str; 2] = ["# ", "## "];
const NONE_FOUND: &str = "None found.";
const ENTRY_OPENING: &str = "- [";
const TITLE_CLOSE: &str = "](";
const URL_CLOSE: char = ')';
const SEGMENT_SEPARATOR: &str = " — ";
const BLOCK_LINE_OPENING: &str = "  - ";
const LIST_ITEM_OPENING: &str = "- ";
const KEY_SEPARATOR: &str = ": ";

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum SourcesSection<'body> {
    Absent,
    DeclaredEmpty {
        span: LineSpan<'body>,
        unread: Vec<UnreadLine>,
    },
    /// Neither a source nor `None found.`; `unread` may hold lines.
    UndeclaredEmpty {
        span: LineSpan<'body>,
        unread: Vec<UnreadLine>,
    },
    Populated {
        span: LineSpan<'body>,
        entries: Vec<CitedSource>,
        unread: Vec<UnreadLine>,
    },
}

impl<'body> SourcesSection<'body> {
    /// Lines are numbered from 1 within `body`, frontmatter or not.
    #[must_use]
    pub fn parse(body: &'body str) -> Self {
        let mut lines = lines::numbered(body);
        let Some(heading) = lines.find(|line| line.text == SOURCES_HEADING)
        else {
            return Self::Absent;
        };
        let mut reading = SectionReading::opened_at(heading.number, body);
        lines
            .take_while(|line| !closes_the_section(line.text))
            .for_each(|line| reading.read(&line));
        reading.closed()
    }

    #[must_use]
    pub fn entries(&self) -> &[CitedSource] {
        match self {
            Self::Populated { entries, .. } => entries,
            Self::Absent
            | Self::DeclaredEmpty { .. }
            | Self::UndeclaredEmpty { .. } => &[],
        }
    }

    #[must_use]
    pub fn unread(&self) -> &[UnreadLine] {
        match self {
            Self::DeclaredEmpty { unread, .. }
            | Self::UndeclaredEmpty { unread, .. }
            | Self::Populated { unread, .. } => unread,
            Self::Absent => &[],
        }
    }

    #[must_use]
    pub const fn span(&self) -> Option<LineSpan<'body>> {
        match self {
            Self::DeclaredEmpty { span, .. }
            | Self::UndeclaredEmpty { span, .. }
            | Self::Populated { span, .. } => Some(*span),
            Self::Absent => None,
        }
    }
}

fn closes_the_section(text: &str) -> bool {
    CLOSING_HEADINGS
        .iter()
        .any(|heading| text.starts_with(heading))
}

struct SectionReading<'body> {
    body: &'body str,
    start: usize,
    last_source_line: usize,
    entries: Vec<CitedSource>,
    unread: Vec<UnreadLine>,
    prose_since_last_source_line: Vec<UnreadLine>,
    declares_none_found: bool,
    adjacency: BlockAdjacency,
}

enum BlockAdjacency {
    AfterEntry,
    Detached,
}

enum SectionLine {
    Ignored,
    NoneFound,
    Entry(CitedSource),
    Block(MetadataPair),
    UnreadListItem,
    Prose,
}

impl SectionLine {
    fn classify(text: &str) -> Self {
        if text.trim().is_empty() {
            return Self::Ignored;
        }
        if text == NONE_FOUND {
            return Self::NoneFound;
        }
        CitedSource::parse(text)
            .map(Self::Entry)
            .or_else(|| MetadataPair::parse(text).map(Self::Block))
            .unwrap_or_else(|| {
                if text.trim_start().starts_with(LIST_ITEM_OPENING) {
                    Self::UnreadListItem
                } else {
                    Self::Prose
                }
            })
    }
}

impl<'body> SectionReading<'body> {
    const fn opened_at(start: usize, body: &'body str) -> Self {
        Self {
            body,
            start,
            last_source_line: start,
            entries: Vec::new(),
            unread: Vec::new(),
            prose_since_last_source_line: Vec::new(),
            declares_none_found: false,
            adjacency: BlockAdjacency::Detached,
        }
    }

    fn read(&mut self, line: &Line<'_>) {
        match SectionLine::classify(line.text) {
            SectionLine::Ignored => {}
            SectionLine::Prose => {
                self.prose_since_last_source_line.push(UnreadLine::of(line));
                self.adjacency = BlockAdjacency::Detached;
            }
            SectionLine::NoneFound => {
                self.reach_source_line(line);
                self.declares_none_found = true;
                self.adjacency = BlockAdjacency::Detached;
            }
            SectionLine::Entry(entry) => {
                self.reach_source_line(line);
                self.entries.push(entry);
                self.adjacency = BlockAdjacency::AfterEntry;
            }
            SectionLine::Block(pair) => {
                self.reach_source_line(line);
                self.attach(pair, line);
            }
            SectionLine::UnreadListItem => {
                self.reach_source_line(line);
                self.leave_unread(line);
            }
        }
    }

    fn reach_source_line(&mut self, line: &Line<'_>) {
        self.unread.append(&mut self.prose_since_last_source_line);
        self.last_source_line = line.number;
    }

    fn attach(&mut self, pair: MetadataPair, line: &Line<'_>) {
        let entry_above = match self.adjacency {
            BlockAdjacency::AfterEntry => self.entries.last_mut(),
            BlockAdjacency::Detached => None,
        };
        match entry_above {
            Some(entry) => entry.metadata.push(pair),
            None => self.leave_unread(line),
        }
    }

    fn leave_unread(&mut self, line: &Line<'_>) {
        self.unread.push(UnreadLine::of(line));
        self.adjacency = BlockAdjacency::Detached;
    }

    fn closed(self) -> SourcesSection<'body> {
        let span = LineSpan {
            body: self.body,
            start: self.start,
            end: self.last_source_line + 1,
        };
        let unread = self.unread;
        if !self.entries.is_empty() {
            return SourcesSection::Populated {
                span,
                entries: self.entries,
                unread,
            };
        }
        if self.declares_none_found {
            SourcesSection::DeclaredEmpty { span, unread }
        } else {
            SourcesSection::UndeclaredEmpty { span, unread }
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct CitedSource {
    pub title: String,
    pub url: String,
    pub tier: TierReading,
    pub venue: Option<String>,
    pub metadata: Vec<MetadataPair>,
}

impl CitedSource {
    fn parse(line: &str) -> Option<Self> {
        let rest = line.strip_prefix(ENTRY_OPENING)?;
        rest.match_indices(TITLE_CLOSE)
            .filter_map(|(close, _)| {
                let title = &rest[..close];
                let link_and_rest = &rest[close + TITLE_CLOSE.len()..];
                Self::entry_after_title(title, link_and_rest)
            })
            .reduce(Self::or_later_with_tier_text)
    }

    fn or_later_with_tier_text(self, later: Self) -> Self {
        if later.has_tier_text() {
            later
        } else {
            self
        }
    }

    const fn has_tier_text(&self) -> bool {
        matches!(self.tier, TierReading::Parsed(_))
    }

    fn entry_after_title(title: &str, link_and_rest: &str) -> Option<Self> {
        if title.is_empty() {
            return None;
        }
        let (url, rest) = url_and_rest(link_and_rest)?;
        let (tier_text, venue) = tier_and_venue(rest)?;
        Some(Self {
            title: title.to_owned(),
            url: url.to_owned(),
            tier: TierReading::of(tier_text),
            venue: venue.map(str::to_owned),
            metadata: Vec::new(),
        })
    }
}

fn url_and_rest(link_and_rest: &str) -> Option<(&str, &str)> {
    let (url, rest) = link_and_rest.split_once(URL_CLOSE)?;
    let well_formed = !url.is_empty() && !url.chars().any(char::is_whitespace);
    well_formed.then_some((url, rest))
}

fn tier_and_venue(rest: &str) -> Option<(&str, Option<&str>)> {
    let segments = rest
        .strip_prefix(SEGMENT_SEPARATOR)
        .filter(|segments| !segments.is_empty())?;
    Some(match segments.split_once(SEGMENT_SEPARATOR) {
        Some((tier_text, venue)) => {
            (tier_text, Some(venue).filter(|venue| !venue.is_empty()))
        }
        None => (segments, None),
    })
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct MetadataPair {
    pub key: String,
    pub value: String,
}

impl MetadataPair {
    fn parse(line: &str) -> Option<Self> {
        let (key, value) = line
            .strip_prefix(BLOCK_LINE_OPENING)?
            .split_once(KEY_SEPARATOR)?;
        let well_formed = is_block_key(key)
            && value.chars().any(|character| !character.is_whitespace());
        well_formed.then(|| Self {
            key: key.to_owned(),
            value: value.to_owned(),
        })
    }
}

fn is_block_key(key: &str) -> bool {
    let mut characters = key.chars();
    characters
        .next()
        .is_some_and(|first| first.is_ascii_lowercase())
        && characters.all(|character| {
            character.is_ascii_lowercase()
                || character.is_ascii_digit()
                || character == '_'
        })
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum TierReading {
    Parsed(TierText),
    /// The first segment after the link, as written: an entry that leaves
    /// out its tier has its venue read here.
    Rejected(String),
}

impl TierReading {
    #[must_use]
    pub fn of(tier_text: &str) -> Self {
        TierText::parse(tier_text).map_or_else(
            |rejection| Self::Rejected(rejection.into_text()),
            Self::Parsed,
        )
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct UnreadLine {
    pub line: usize,
    pub text: String,
}

impl UnreadLine {
    fn of(line: &Line<'_>) -> Self {
        Self {
            line: line.number,
            text: line.text.to_owned(),
        }
    }
}

/// From the heading's line up to, not including, `end`, the first line after
/// the section.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct LineSpan<'body> {
    body: &'body str,
    start: usize,
    end: usize,
}

impl<'body> LineSpan<'body> {
    #[must_use]
    pub const fn start(self) -> usize {
        self.start
    }

    #[must_use]
    pub const fn end(self) -> usize {
        self.end
    }

    /// The text before the section and the text after it, as written.
    #[must_use]
    pub fn split(self) -> (&'body str, &'body str) {
        let before = &self.body[..lines::offset_of(self.body, self.start)];
        let after = &self.body[lines::offset_of(self.body, self.end)..];
        (before, after)
    }
}
