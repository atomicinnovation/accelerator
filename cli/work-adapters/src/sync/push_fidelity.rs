//! Judges the read-back that follows a push: whether the tracker stored the
//! body with the meaning it was sent with, and which lines show it did not.

use std::ops::Range;

use similar::DiffOp;
use similar::TextDiff;
use work::section_diff::frontmatter_and_body;
use work::section_diff::SectionDiff;
use work::sync::BodyEquivalence;
use work::sync::ChangedLine;
use work::sync::ChangedLines;
use work::sync::PushFidelity;
use work::sync::PushOrigin;
use work::sync::PushVerdict;

use crate::sync::body_comparison::BodyComparison;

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
        let fidelity = match origin {
            PushOrigin::Pushed | PushOrigin::Created => {
                self.push_fidelity(sent, read_back)
            }
            PushOrigin::CreatedEarlier => PushFidelity::Unjudged,
        };
        PushVerdict::on(origin, fidelity)
    }

    /// Whether the `remote_projection` read back after pushing
    /// `local_content` means what was sent, and if not, where it differs.
    #[must_use]
    pub fn push_fidelity(
        &self,
        local_content: &str,
        remote_projection: Option<&str>,
    ) -> PushFidelity {
        let Some(projection) = remote_projection else {
            return PushFidelity::Unjudged;
        };
        let (_, local_body) = frontmatter_and_body(local_content);
        if self.rejects(&local_body) {
            return PushFidelity::Unjudged;
        }
        let Ok(stored_body) = self.local_body(projection) else {
            return PushFidelity::Unjudged;
        };
        if self.equivalence_to_rendered(&local_body, &stored_body)
            == BodyEquivalence::Equivalent
        {
            return PushFidelity::Preserved;
        }
        let changes = ChangedLines::of(
            self.differing_sections_as_written(&local_body, &stored_body)
                .iter()
                .flat_map(|section| changed_lines(section, self))
                .collect(),
        )
        .unwrap_or_else(|| {
            ChangedLines::across_whole_body(&local_body, &stored_body)
        });
        PushFidelity::Rewritten { changes }
    }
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
        SectionLines::of(section)
            .hunks()
            .map(|hunk| hunk.changed_line(section))
            .collect()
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
    let lines = SectionLines::of(section);
    lines
        .hunks()
        .filter(|hunk| {
            !comparison.reads_alike(&section.local, &lines.spliced(hunk))
        })
        .map(|hunk| hunk.changed_line(section))
        .collect()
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

    /// The sent section with `hunk`'s stored lines in place of its sent
    /// ones.
    fn spliced(&self, hunk: &Hunk) -> String {
        let mut spliced = self.sent[..hunk.sent_lines.start].concat();
        spliced.push_str(&hunk.stored);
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
        ChangedLine {
            section: section.name.clone(),
            sent: without_line_ending(&self.sent),
            stored: without_line_ending(&self.stored),
        }
    }
}

fn without_line_ending(lines: &str) -> String {
    lines.trim_end_matches(['\n', '\r']).to_owned()
}
