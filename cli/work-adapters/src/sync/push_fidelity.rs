//! Judges the read-back that follows a push: whether the tracker stored the
//! body with the meaning it was sent with, and which lines show it did not.

use std::ops::Range;

use corpus::body::equivalent;
use corpus::body::Body;
use similar::DiffOp;
use similar::TextDiff;
use tracker::Unstorable;
use work::section_diff::frontmatter_and_body;
use work::section_diff::SectionDiff;
use work::sync::BodyEquivalence;
use work::sync::ChangedLine;
use work::sync::ChangedLines;
use work::sync::LineSpan;
use work::sync::PushFidelity;
use work::sync::PushOrigin;
use work::sync::PushVerdict;
use work::sync::RewriteDigest;
use work::sync::StorageLimit;

use crate::sync::body_comparison::BodyComparison;
use crate::sync::digest;

impl BodyComparison<'_> {
    /// The verdict on `read_back` after `sent` reached the tracker from
    /// `origin`.
    #[must_use]
    pub fn push_verdict(
        &self,
        origin: PushOrigin,
        sent: &str,
        read_back: Option<&str>,
    ) -> PushVerdict {
        PushVerdict::on(
            origin,
            read_back.map(|stored| self.push_fidelity(sent, stored)),
        )
    }

    /// Whether the `remote_projection` read back after pushing
    /// `local_content` means what was sent, and if not, where it differs.
    #[must_use]
    pub fn push_fidelity(
        &self,
        local_content: &str,
        remote_projection: &str,
    ) -> PushFidelity {
        let (_, local_body) = frontmatter_and_body(local_content);
        let body_line =
            local_content.lines().count() - local_body.lines().count();
        if self.rejects(&local_body) {
            return PushFidelity::Unjudgeable;
        }
        let Ok(stored_body) = self.local_body(remote_projection) else {
            return PushFidelity::Unjudgeable;
        };
        if self.equivalence_to_rendered(&local_body, &stored_body)
            == BodyEquivalence::Equivalent
        {
            return PushFidelity::Preserved;
        }
        let in_file = |line: ChangedLine| ChangedLine {
            span: line.span.map(|span| LineSpan {
                first: body_line + span.first,
                ..span
            }),
            ..line
        };
        let whole_body = whole_body(&local_body, &stored_body);
        let changes = self
            .digested_changes(
                &self.differing_sections_as_written(&local_body, &stored_body),
                in_file,
            )
            .or_else(|| {
                self.digested_changes(
                    std::slice::from_ref(&whole_body),
                    in_file,
                )
            })
            .unwrap_or_else(|| {
                ChangedLines::of(
                    ChangedLine::new(
                        whole_body.name,
                        whole_body.local,
                        whole_body.remote,
                    ),
                    [],
                    digest_of,
                )
            });
        PushFidelity::Rewritten { changes }
    }
}

impl BodyComparison<'_> {
    fn digested_changes(
        &self,
        sections: &[SectionDiff],
        in_file: impl Fn(ChangedLine) -> ChangedLine,
    ) -> Option<ChangedLines> {
        digested(
            sections
                .iter()
                .flat_map(|section| changed_lines(section, self))
                .map(in_file),
        )
    }
}

/// The body as one section, for a rewrite that no one section holds, such as
/// sections stored in another order.
fn whole_body(sent: &str, stored: &str) -> SectionDiff {
    SectionDiff {
        name: "(whole body)".to_owned(),
        local_line: Some(0),
        local: sent.to_owned(),
        remote: stored.to_owned(),
    }
}

/// `lines` under the digest of all they hold, unless there are none.
pub fn digested(
    lines: impl IntoIterator<Item = ChangedLine>,
) -> Option<ChangedLines> {
    let mut lines = lines.into_iter();
    let first = lines.next()?;
    Some(ChangedLines::of(first, lines, digest_of))
}

fn digest_of(lines: &[ChangedLine]) -> RewriteDigest {
    let mut content = String::new();
    for text in lines
        .iter()
        .flat_map(|line| [&line.section, &line.sent, &line.stored])
    {
        content.push_str(&text.len().to_string());
        content.push(':');
        content.push_str(text);
    }
    RewriteDigest::new(digest::sha256_hex(content.as_bytes()))
}

/// The lines of `section` the tracker changed the meaning of, each hunk
/// judged in its section; every changed hunk when none alone does.
#[must_use]
pub fn changed_lines(
    section: &SectionDiff,
    comparison: &BodyComparison<'_>,
) -> Vec<ChangedLine> {
    let meaningful = meaningful_hunks(section, comparison);
    if meaningful.is_empty() {
        SectionReading::of(section, comparison).changed_lines(|_| true)
    } else {
        meaningful
    }
}

/// The hunks of `section` whose stored lines, spliced in place of the
/// sent ones, change how the section reads.
#[must_use]
pub fn meaningful_hunks(
    section: &SectionDiff,
    comparison: &BodyComparison<'_>,
) -> Vec<ChangedLine> {
    let sent = comparison.as_stored(&section.local);
    SectionReading::of(section, comparison)
        .changed_lines(|as_stored| !equivalent(&sent, as_stored))
}

/// A section's hunks, each read in the section it was sent in.
struct SectionReading<'a> {
    section: &'a SectionDiff,
    comparison: &'a BodyComparison<'a>,
    lines: SectionLines<'a>,
    unstorable: Option<Unstorable>,
}

impl<'a> SectionReading<'a> {
    fn of(
        section: &'a SectionDiff,
        comparison: &'a BodyComparison<'a>,
    ) -> Self {
        Self {
            section,
            comparison,
            lines: SectionLines::of(section),
            unstorable: comparison.unstorable(&section.local),
        }
    }

    /// The changed line of each hunk whose section, read with only that hunk
    /// as stored, `is_shown`.
    fn changed_lines(
        &self,
        is_shown: impl Fn(&Body) -> bool,
    ) -> Vec<ChangedLine> {
        self.lines
            .hunks()
            .filter_map(|hunk| {
                let as_stored = self.read_with(&hunk, &hunk.stored);
                is_shown(&as_stored).then(|| {
                    hunk.changed_line(self.section)
                        .limited_by(self.limit_of(&hunk, &as_stored))
                })
            })
            .collect()
    }

    fn read_with(&self, hunk: &Hunk, lines: &str) -> Body {
        self.comparison.as_stored(&self.lines.spliced(hunk, lines))
    }

    /// What `hunk`, which reads `as_stored`, owes to characters the tracker
    /// cannot store: the whole change when storing only them otherwise reads
    /// the same.
    fn limit_of(&self, hunk: &Hunk, as_stored: &Body) -> Option<StorageLimit> {
        let unstorable = self.unstorable.as_ref()?;
        let characters: Vec<char> = unstorable
            .characters
            .iter()
            .filter(|lost| hunk.sent_lines.contains(&lost.line))
            .map(|lost| lost.character)
            .collect();
        if characters.is_empty() {
            return None;
        }
        let unavoidable: String = unstorable
            .as_stored
            .split_inclusive('\n')
            .skip(hunk.sent_lines.start)
            .take(hunk.sent_lines.len())
            .collect();
        Some(StorageLimit {
            characters,
            is_sole_cause: equivalent(
                as_stored,
                &self.read_with(hunk, &unavoidable),
            ),
        })
    }
}

struct SectionLines<'a> {
    sent: Vec<&'a str>,
    stored: Vec<&'a str>,
    ops: Vec<DiffOp>,
}

impl<'a> SectionLines<'a> {
    fn of(section: &'a SectionDiff) -> Self {
        let diff = TextDiff::from_lines(&section.local, &section.remote);
        Self {
            sent: diff.old_slices().to_vec(),
            stored: diff.new_slices().to_vec(),
            ops: diff.ops().to_vec(),
        }
    }

    /// Each run of adjacent changes, however many lines each side holds,
    /// widened over the unchanged lines around it while neither side holds
    /// any text, so a change of line boundaries shows the lines it joins
    /// or splits.
    fn hunks(&self) -> impl Iterator<Item = Hunk> + '_ {
        let mut hunks: Vec<(Range<usize>, Range<usize>)> = Vec::new();
        let mut open = false;
        for op in &self.ops {
            if matches!(op, DiffOp::Equal { .. }) {
                open = false;
                continue;
            }
            match hunks.last_mut() {
                Some((sent, stored)) if open => {
                    sent.end = op.old_range().end;
                    stored.end = op.new_range().end;
                }
                _ => hunks.push((op.old_range(), op.new_range())),
            }
            open = true;
        }
        hunks.into_iter().map(|(sent, stored)| {
            let (sent, stored) = self.showing_text(sent, stored);
            Hunk {
                sent: self.sent[sent.clone()].concat(),
                stored: self.stored[stored].concat(),
                sent_lines: sent,
            }
        })
    }

    fn showing_text(
        &self,
        mut sent: Range<usize>,
        mut stored: Range<usize>,
    ) -> (Range<usize>, Range<usize>) {
        let is_blank =
            |lines: &[&str]| lines.iter().all(|line| line.trim().is_empty());
        while is_blank(&self.sent[sent.clone()])
            && is_blank(&self.stored[stored.clone()])
        {
            let before = sent.start > 0 && stored.start > 0;
            let after =
                sent.end < self.sent.len() && stored.end < self.stored.len();
            if !before && !after {
                break;
            }
            if before {
                sent.start -= 1;
                stored.start -= 1;
            }
            if after {
                sent.end += 1;
                stored.end += 1;
            }
        }
        (sent, stored)
    }

    /// The sent section with `lines` in place of `hunk`'s sent ones.
    fn spliced(&self, hunk: &Hunk, lines: &str) -> String {
        let mut spliced = self.sent[..hunk.sent_lines.start].concat();
        spliced.push_str(lines);
        spliced.push_str(&self.sent[hunk.sent_lines.end..].concat());
        spliced
    }
}

struct Hunk {
    sent: String,
    stored: String,
    sent_lines: Range<usize>,
}

impl Hunk {
    fn changed_line(&self, section: &SectionDiff) -> ChangedLine {
        let line = ChangedLine::new(
            section.name.clone(),
            without_line_ending(&self.sent),
            without_line_ending(&self.stored),
        );
        match section.local_line {
            Some(before) => line.at(LineSpan {
                first: before + self.sent_lines.start + 1,
                count: self.sent_lines.len(),
            }),
            None => line,
        }
    }
}

fn without_line_ending(lines: &str) -> String {
    lines.trim_end_matches(['\n', '\r']).to_owned()
}
