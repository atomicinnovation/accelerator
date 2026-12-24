//! The rule that sets, keeps, accepts and clears the mark a baseline entry
//! carries while the tracker holds a push it stored with a different meaning.

use crate::sync::classify::BodyAgreement;
use crate::sync::push_fidelity::ChangedLines;
use crate::sync::push_fidelity::PushFidelity;
use crate::sync::push_fidelity::RewrittenLines;

/// How a baseline write treats the mark the entry already holds.
#[derive(Debug, Clone, Copy)]
pub enum MarkChange<'a> {
    /// A push's own read-back judged the body sent.
    Judged(&'a PushFidelity),
    /// A create judged its new issue; no earlier issue's mark carries over.
    Fresh(&'a PushFidelity),
    Clear,
    Keep,
    /// A person accepted the rewrite the entry is marked with.
    Accept,
}

impl MarkChange<'_> {
    /// How a write that reconciles without pushing a body treats the mark:
    /// cleared once classification confirmed the bodies agree, else kept.
    #[must_use]
    pub const fn after_reconciliation(agreement: BodyAgreement) -> Self {
        match agreement {
            BodyAgreement::Agreed => Self::Clear,
            BodyAgreement::Unconfirmed => Self::Keep,
        }
    }
}

/// The mark an entry holds before a write.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum MarkStanding {
    Unmarked,
    Marked,
    /// A person accepted the rewrite the entry is marked with.
    Accepted(RewrittenLines),
    /// A mark a later build wrote, which this one cannot read.
    Unreadable,
}

/// What a write does to the mark the entry holds.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum MarkTransition<'a> {
    Keep,
    Clear,
    Mark(&'a ChangedLines),
    Accept,
}

impl<'a> MarkChange<'a> {
    /// What this change does to an entry whose mark stands as `standing`.
    #[must_use]
    pub fn over(self, standing: &MarkStanding) -> MarkTransition<'a> {
        match self {
            Self::Keep | Self::Judged(PushFidelity::Unjudged) => {
                MarkTransition::Keep
            }
            Self::Judged(PushFidelity::Rewritten { changes }) => match standing
            {
                MarkStanding::Accepted(accepted)
                    if *accepted
                        == RewrittenLines::bounded(
                            changes.as_slice().to_vec(),
                        ) =>
                {
                    MarkTransition::Keep
                }
                _ => MarkTransition::Mark(changes),
            },
            Self::Fresh(PushFidelity::Rewritten { changes }) => {
                MarkTransition::Mark(changes)
            }
            Self::Clear
            | Self::Judged(PushFidelity::Preserved)
            | Self::Fresh(PushFidelity::Preserved | PushFidelity::Unjudged) => {
                MarkTransition::Clear
            }
            Self::Accept => match standing {
                MarkStanding::Marked | MarkStanding::Accepted(_) => {
                    MarkTransition::Accept
                }
                MarkStanding::Unmarked | MarkStanding::Unreadable => {
                    MarkTransition::Keep
                }
            },
        }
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

    fn standings() -> [MarkStanding; 4] {
        [
            MarkStanding::Unmarked,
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
                MarkTransition::Clear,
                "{standing:?}"
            );
        }
    }

    #[test]
    fn a_push_without_a_verdict_keeps_whatever_mark_stood() {
        for standing in standings() {
            assert_eq!(
                MarkChange::Judged(&PushFidelity::Unjudged).over(&standing),
                MarkTransition::Keep,
                "{standing:?}"
            );
        }
    }

    #[test]
    fn a_create_carries_over_no_earlier_mark() {
        let changes = ChangedLines::from(change("Notes"));
        for standing in standings() {
            assert_eq!(
                MarkChange::Fresh(&PushFidelity::Unjudged).over(&standing),
                MarkTransition::Clear,
                "{standing:?}"
            );
            assert_eq!(
                MarkChange::Fresh(&rewritten(&changes)).over(&standing),
                MarkTransition::Mark(&changes),
                "{standing:?}"
            );
        }
    }

    #[test]
    fn a_reconciliation_clears_only_when_the_bodies_agreed() {
        for standing in standings() {
            assert_eq!(
                MarkChange::after_reconciliation(BodyAgreement::Agreed)
                    .over(&standing),
                MarkTransition::Clear,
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
            (MarkStanding::Unmarked, MarkTransition::Keep),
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
