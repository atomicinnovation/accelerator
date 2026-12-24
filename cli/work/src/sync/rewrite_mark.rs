//! The rule that decides what a baseline entry records of the tracker's
//! copy of the last body pushed, and so whether a rewrite still stands.

use crate::sync::classify::BodyAgreement;
use crate::sync::push_fidelity::ChangedLines;
use crate::sync::push_fidelity::PushFidelity;
use crate::sync::push_fidelity::RewrittenLines;

/// How a baseline write treats the mark the entry already holds.
#[derive(Debug, Clone, Copy)]
pub enum MarkChange<'a> {
    /// The tracker's copy was read and judged against the body last sent.
    Judged(&'a PushFidelity),
    /// A push reached the tracker and could not be read back.
    Unread,
    /// The entry describes a new issue, judged if it was read back; no
    /// earlier issue's mark carries over.
    Created(Option<&'a PushFidelity>),
    /// The two bodies were found, or made, to agree.
    Agreed,
    Keep,
    /// A person accepted the rewrite the entry is marked with.
    Accept,
}

impl MarkChange<'_> {
    /// How a write that reconciles without pushing a body treats the mark.
    #[must_use]
    pub const fn after_reconciliation(agreement: BodyAgreement) -> Self {
        match agreement {
            BodyAgreement::Agreed => Self::Agreed,
            BodyAgreement::Unconfirmed => Self::Keep,
        }
    }
}

/// What an entry records of the last body pushed, before a write.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum MarkStanding {
    /// Nothing: no push was judged, or an older build dropped the record.
    Unjudged,
    Preserved,
    Unjudgeable,
    Marked,
    /// A person accepted the rewrite the entry is marked with.
    Accepted(RewrittenLines),
    /// A record a later build wrote, which this one cannot read.
    Unreadable,
}

impl MarkStanding {
    /// Whether a sync that finds the item otherwise unchanged must read the
    /// tracker's copy, since nothing says it kept the body's meaning.
    #[must_use]
    pub const fn awaits_judgement(&self) -> bool {
        matches!(self, Self::Unjudged)
    }

    const fn is_marked(&self) -> bool {
        matches!(self, Self::Marked | Self::Accepted(_) | Self::Unreadable)
    }
}

/// What a write leaves the entry recording.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum MarkTransition<'a> {
    Keep,
    Forget,
    Preserve,
    Unjudgeable,
    Mark(&'a ChangedLines),
    Accept,
}

impl<'a> MarkChange<'a> {
    /// What this change does to an entry that stands as `standing`. A mark
    /// is replaced only on evidence, so a push that yields no verdict leaves
    /// it standing.
    #[must_use]
    pub fn over(self, standing: &MarkStanding) -> MarkTransition<'a> {
        match self {
            Self::Keep => MarkTransition::Keep,
            Self::Agreed => MarkTransition::Preserve,
            Self::Unread | Self::Judged(PushFidelity::Unjudgeable)
                if standing.is_marked() =>
            {
                MarkTransition::Keep
            }
            Self::Unread | Self::Created(None) => MarkTransition::Forget,
            Self::Judged(PushFidelity::Rewritten { changes })
                if standing.accepts(changes) =>
            {
                MarkTransition::Keep
            }
            Self::Judged(fidelity) | Self::Created(Some(fidelity)) => {
                match fidelity {
                    PushFidelity::Preserved => MarkTransition::Preserve,
                    PushFidelity::Unjudgeable => MarkTransition::Unjudgeable,
                    PushFidelity::Rewritten { changes } => {
                        MarkTransition::Mark(changes)
                    }
                }
            }
            Self::Accept => match standing {
                MarkStanding::Marked | MarkStanding::Accepted(_) => {
                    MarkTransition::Accept
                }
                MarkStanding::Unjudged
                | MarkStanding::Preserved
                | MarkStanding::Unjudgeable
                | MarkStanding::Unreadable => MarkTransition::Keep,
            },
        }
    }
}

impl MarkStanding {
    fn accepts(&self, changes: &ChangedLines) -> bool {
        matches!(
            self,
            Self::Accepted(accepted)
                if *accepted
                    == RewrittenLines::bounded(changes.as_slice().to_vec())
        )
    }
}

#[cfg(test)]
mod tests {
    use super::MarkChange;
    use super::MarkStanding;
    use super::MarkTransition;
    use crate::sync::classify::BodyAgreement;
    use crate::sync::push_fidelity::ChangedLine;
    use crate::sync::push_fidelity::ChangedLines;
    use crate::sync::push_fidelity::PushFidelity;
    use crate::sync::push_fidelity::RewrittenLines;

    fn change(section: &str) -> ChangedLine {
        ChangedLine {
            section: section.to_owned(),
            sent: "See crates.io.".to_owned(),
            stored: "See [crates.io](<http://crates.io>).".to_owned(),
        }
    }

    fn rewritten(changes: &ChangedLines) -> PushFidelity {
        PushFidelity::Rewritten {
            changes: changes.clone(),
        }
    }

    fn accepted(section: &str) -> MarkStanding {
        MarkStanding::Accepted(RewrittenLines::bounded(vec![change(section)]))
    }

    fn standings() -> [MarkStanding; 6] {
        [
            MarkStanding::Unjudged,
            MarkStanding::Preserved,
            MarkStanding::Unjudgeable,
            MarkStanding::Marked,
            accepted("Earlier"),
            MarkStanding::Unreadable,
        ]
    }

    #[test]
    fn a_verdict_replaces_whatever_mark_stood() {
        let changes = ChangedLines::from(change("Notes"));
        let rewrite = rewritten(&changes);
        for standing in standings() {
            assert_eq!(
                MarkChange::Judged(&rewrite).over(&standing),
                MarkTransition::Mark(&changes),
                "{standing:?}"
            );
            assert_eq!(
                MarkChange::Judged(&PushFidelity::Preserved).over(&standing),
                MarkTransition::Preserve,
                "{standing:?}"
            );
        }
    }

    #[test]
    fn a_push_without_a_verdict_keeps_only_a_mark() {
        for standing in standings() {
            let unread = MarkChange::Unread.over(&standing);
            let unjudgeable =
                MarkChange::Judged(&PushFidelity::Unjudgeable).over(&standing);

            if standing.is_marked() {
                assert_eq!(unread, MarkTransition::Keep, "{standing:?}");
                assert_eq!(unjudgeable, MarkTransition::Keep, "{standing:?}");
            } else {
                assert_eq!(unread, MarkTransition::Forget, "{standing:?}");
                assert_eq!(
                    unjudgeable,
                    MarkTransition::Unjudgeable,
                    "{standing:?}"
                );
            }
        }
    }

    #[test]
    fn only_an_entry_never_judged_awaits_judgement() {
        for standing in standings() {
            assert_eq!(
                standing.awaits_judgement(),
                standing == MarkStanding::Unjudged,
                "{standing:?}"
            );
        }
    }

    #[test]
    fn a_create_carries_over_no_earlier_mark() {
        let changes = ChangedLines::from(change("Notes"));
        for standing in standings() {
            assert_eq!(
                MarkChange::Created(None).over(&standing),
                MarkTransition::Forget,
                "{standing:?}"
            );
            assert_eq!(
                MarkChange::Created(Some(&rewritten(&changes))).over(&standing),
                MarkTransition::Mark(&changes),
                "{standing:?}"
            );
        }
    }

    #[test]
    fn a_reconciliation_settles_only_when_the_bodies_agreed() {
        for standing in standings() {
            assert_eq!(
                MarkChange::after_reconciliation(BodyAgreement::Agreed)
                    .over(&standing),
                MarkTransition::Preserve,
                "{standing:?}"
            );
            assert_eq!(
                MarkChange::after_reconciliation(BodyAgreement::Unconfirmed)
                    .over(&standing),
                MarkTransition::Keep,
                "{standing:?}"
            );
        }
    }

    #[test]
    fn only_a_readable_mark_can_be_accepted() {
        for (standing, transition) in [
            (MarkStanding::Unjudged, MarkTransition::Keep),
            (MarkStanding::Preserved, MarkTransition::Keep),
            (MarkStanding::Unjudgeable, MarkTransition::Keep),
            (MarkStanding::Marked, MarkTransition::Accept),
            (accepted("Notes"), MarkTransition::Accept),
            (MarkStanding::Unreadable, MarkTransition::Keep),
        ] {
            assert_eq!(
                MarkChange::Accept.over(&standing),
                transition,
                "{standing:?}"
            );
        }
    }

    #[test]
    fn a_push_rewritten_alike_keeps_the_acceptance() {
        let alike = ChangedLines::from(change("Notes"));
        let otherwise = ChangedLines::from(change("Summary"));

        assert_eq!(
            MarkChange::Judged(&rewritten(&alike)).over(&accepted("Notes")),
            MarkTransition::Keep
        );
        assert_eq!(
            MarkChange::Judged(&rewritten(&otherwise)).over(&accepted("Notes")),
            MarkTransition::Mark(&otherwise)
        );
    }
}
