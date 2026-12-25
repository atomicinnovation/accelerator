//! Whether a tracker stored a pushed body with the meaning it was sent
//! with, and the lines that show where it did not.

/// What a push's read-back says about the body sent.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum PushFidelity {
    Preserved,
    Rewritten {
        changes: ChangedLines,
    },
    /// No read-back can settle it: the remote has no Markdown form, or the
    /// tracker refuses the body sent.
    Unjudgeable,
}

/// Consecutive lines of a work-item file, counted from its first line as 1.
/// A span of no lines is the place before `first`.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct LineSpan {
    pub first: usize,
    pub count: usize,
}

/// What a rewrite owes to characters the tracker cannot store as text.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct StorageLimit {
    /// Each such character sent, once.
    pub characters: Vec<char>,
    /// Whether they account for the whole rewrite, so nothing sent as text
    /// could avoid it.
    pub is_sole_cause: bool,
}

impl StorageLimit {
    /// The limit over all `lines`: their only cause when it is each one's.
    fn over(lines: &[ChangedLine]) -> Option<Self> {
        let mut characters: Vec<char> = lines
            .iter()
            .filter_map(|line| line.limit.as_ref())
            .flat_map(|limit| limit.characters.iter().copied())
            .collect();
        characters.sort_unstable();
        characters.dedup();
        if characters.is_empty() {
            return None;
        }
        let is_sole_cause = lines.iter().all(|line| {
            line.limit.as_ref().is_some_and(|limit| limit.is_sole_cause)
        });
        Some(Self {
            characters,
            is_sole_cause,
        })
    }
}

/// Lines of one section that the tracker stored with a different meaning.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ChangedLine {
    pub section: String,
    /// Where the sent lines were in the file pushed; `None` when they cannot
    /// be placed in it.
    pub span: Option<LineSpan>,
    pub sent: String,
    pub stored: String,
    pub limit: Option<StorageLimit>,
}

impl ChangedLine {
    #[must_use]
    pub fn new(
        section: impl Into<String>,
        sent: impl Into<String>,
        stored: impl Into<String>,
    ) -> Self {
        Self {
            section: section.into(),
            span: None,
            sent: sent.into(),
            stored: stored.into(),
            limit: None,
        }
    }

    #[must_use]
    pub fn limited_by(self, limit: Option<StorageLimit>) -> Self {
        Self { limit, ..self }
    }

    #[must_use]
    pub fn at(self, span: LineSpan) -> Self {
        Self {
            span: Some(span),
            ..self
        }
    }
}

/// Identifies a rewrite by everything it changed, wherever in the file the
/// changed lines were.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct RewriteDigest(String);

impl RewriteDigest {
    #[must_use]
    pub const fn new(value: String) -> Self {
        Self(value)
    }

    #[must_use]
    pub fn as_str(&self) -> &str {
        &self.0
    }
}

/// The lines a rewrite changed: never none, since every rewrite lies
/// somewhere in the body.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ChangedLines {
    lines: Vec<ChangedLine>,
    digest: RewriteDigest,
}

impl ChangedLines {
    /// `first` and `rest` under the digest `digest_of` gives them.
    #[must_use]
    pub fn of(
        first: ChangedLine,
        rest: impl IntoIterator<Item = ChangedLine>,
        digest_of: impl FnOnce(&[ChangedLine]) -> RewriteDigest,
    ) -> Self {
        let lines: Vec<ChangedLine> =
            std::iter::once(first).chain(rest).collect();
        let digest = digest_of(&lines);
        Self { lines, digest }
    }

    #[must_use]
    pub fn as_slice(&self) -> &[ChangedLine] {
        &self.lines
    }

    #[must_use]
    pub const fn digest(&self) -> &RewriteDigest {
        &self.digest
    }
}

/// How many changed lines a notice shows before counting the rest.
pub const SHOWN_LINES: usize = 5;

/// The most bytes a notice shows of either side of a changed line.
pub const LINE_BYTES: usize = 200;

/// How much of what two long sides share is shown before they differ.
const SHARED_BYTES: usize = 40;

/// A rewrite cut to what a notice shows, so every rendering of it shows the
/// same text, under the digest of all it changed.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct RewrittenLines {
    /// Every section a changed line falls in, shown or not.
    pub sections: Vec<String>,
    pub lines: Vec<ChangedLine>,
    /// The changed lines left unshown.
    pub more: usize,
    /// Whether any shown line is an excerpt.
    pub cut: bool,
    /// What every changed line, shown or not, owes to the tracker's limits.
    pub limit: Option<StorageLimit>,
    pub digest: RewriteDigest,
}

impl RewrittenLines {
    #[must_use]
    pub fn bounded(changes: &ChangedLines) -> Self {
        let all = changes.as_slice();
        let lines: Vec<ChangedLine> =
            all.iter().take(SHOWN_LINES).map(excerpt_of).collect();
        Self {
            sections: sections_of(all),
            more: all.len().saturating_sub(SHOWN_LINES),
            cut: lines.iter().zip(all).any(|(shown, whole)| {
                (&shown.sent, &shown.stored) != (&whole.sent, &whole.stored)
            }),
            limit: StorageLimit::over(all),
            lines,
            digest: changes.digest().clone(),
        }
    }
}

/// The sections `lines` fall in, each once, in order of first appearance.
#[must_use]
pub fn sections_of(lines: &[ChangedLine]) -> Vec<String> {
    let mut sections: Vec<String> = Vec::new();
    for line in lines {
        if !sections.contains(&line.section) {
            sections.push(line.section.clone());
        }
    }
    sections
}

/// `line` with each long side cut, and both opened near where they first
/// differ, so two excerpts are never the same text.
fn excerpt_of(line: &ChangedLine) -> ChangedLine {
    let shared: usize = line
        .sent
        .chars()
        .zip(line.stored.chars())
        .take_while(|(sent, stored)| sent == stored)
        .map(|(character, _)| character.len_utf8())
        .sum();
    let start = if shared > LINE_BYTES - SHARED_BYTES {
        boundary_at_or_before(&line.sent, shared - SHARED_BYTES)
    } else {
        0
    };
    ChangedLine {
        sent: excerpt(&line.sent, start),
        stored: excerpt(&line.stored, start),
        limit: None,
        ..line.clone()
    }
}

fn excerpt(side: &str, start: usize) -> String {
    let opening = if start > 0 { "…" } else { "" };
    let rest = &side[start..];
    if rest.len() <= LINE_BYTES {
        format!("{opening}{rest}")
    } else {
        let end = boundary_at_or_before(rest, LINE_BYTES);
        format!("{opening}{}…", &rest[..end])
    }
}

fn boundary_at_or_before(text: &str, index: usize) -> usize {
    (0..=index)
        .rev()
        .find(|&index| text.is_char_boundary(index))
        .unwrap_or_default()
}

#[cfg(test)]
mod tests {
    use super::ChangedLine;
    use super::ChangedLines;
    use super::RewriteDigest;
    use super::RewrittenLines;
    use super::StorageLimit;

    fn bounded(lines: impl IntoIterator<Item = ChangedLine>) -> RewrittenLines {
        let mut lines = lines.into_iter();
        let first = lines.next().unwrap_or_else(|| unreachable!("a line"));
        RewrittenLines::bounded(&ChangedLines::of(first, lines, |_| {
            RewriteDigest::new("all".to_owned())
        }))
    }

    fn side(length: usize) -> String {
        "a".repeat(length)
    }

    #[test]
    fn a_long_side_is_cut_on_a_character_boundary() {
        let across_the_limit = format!("b{}—tail", side(198));

        let bounded =
            bounded(vec![ChangedLine::new("A", across_the_limit, "short")]);

        assert_eq!(bounded.lines[0].sent, format!("b{}…", side(198)));
        assert_eq!(bounded.lines[0].stored, "short");
        assert!(bounded.cut);
    }

    #[test]
    fn sides_of_the_limit_are_shown_whole() {
        let line = ChangedLine::new("A", side(200), "short");

        let bounded = bounded(vec![line.clone()]);

        assert_eq!(bounded.lines, [line]);
        assert!(!bounded.cut);
    }

    #[test]
    fn sides_alike_for_longer_than_the_limit_are_opened_where_they_differ() {
        let bounded = bounded(vec![ChangedLine::new(
            "A",
            format!("{} crates.io", side(300)),
            format!("{} [crates.io](x)", side(300)),
        )]);

        assert_eq!(bounded.lines[0].sent, format!("…{} crates.io", side(39)));
        assert_eq!(
            bounded.lines[0].stored,
            format!("…{} [crates.io](x)", side(39))
        );
        assert!(bounded.cut);
    }

    #[test]
    fn lines_beyond_the_fifth_are_counted_and_their_sections_named() {
        let twelve = (0..12).map(|index| {
            ChangedLine::new(format!("S{}", index / 6), "sent", "stored")
        });

        let bounded = bounded(twelve);

        assert_eq!(bounded.lines.len(), 5);
        assert_eq!(bounded.more, 7);
        assert_eq!(bounded.sections, ["S0", "S1"]);
    }

    fn limited(character: char, is_sole_cause: bool) -> ChangedLine {
        ChangedLine::new("A", "sent", "stored").limited_by(Some(StorageLimit {
            characters: vec![character],
            is_sole_cause,
        }))
    }

    #[test]
    fn a_limit_is_the_sole_cause_only_when_it_is_every_lines() {
        let ordinary = ChangedLine::new("A", "sent", "stored");
        let mut ordinary_unshown = vec![limited('<', true); 5];
        ordinary_unshown.push(ordinary.clone());
        for (lines, expected) in [
            (vec![ordinary], None),
            (
                vec![limited('|', true), limited('&', true)],
                Some((vec!['&', '|'], true)),
            ),
            (
                vec![limited('<', true), limited('<', false)],
                Some((vec!['<'], false)),
            ),
            (vec![limited('<', true); 6], Some((vec!['<'], true))),
            (ordinary_unshown, Some((vec!['<'], false))),
        ] {
            assert_eq!(
                bounded(lines)
                    .limit
                    .map(|limit| (limit.characters, limit.is_sole_cause)),
                expected
            );
        }
    }
}
