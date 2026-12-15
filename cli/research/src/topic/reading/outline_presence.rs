//! Whether a set has an outline, and, when it has none, whether research
//! has begun without one.

use crate::topic::round_documents::OutlineStanding;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum OutlinePresence {
    Present,
    NotYetOutlined,
    MissingBesideFindings,
}

impl OutlinePresence {
    #[must_use]
    pub const fn of(
        standing: Option<&OutlineStanding>,
        finding_count: usize,
    ) -> Self {
        match (standing, finding_count) {
            (Some(_), _) => Self::Present,
            (None, 0) => Self::NotYetOutlined,
            (None, _) => Self::MissingBesideFindings,
        }
    }

    #[must_use]
    pub const fn name(self) -> &'static str {
        match self {
            Self::Present => "present",
            Self::NotYetOutlined => "not-yet-outlined",
            Self::MissingBesideFindings => "missing-beside-findings",
        }
    }
}

#[cfg(test)]
mod tests {
    use super::OutlinePresence;
    use crate::topic::layout::kind::RoundDocument;
    use crate::topic::recognition::UnrecognisedReason;
    use crate::topic::round_documents::DocumentRemedy;
    use crate::topic::round_documents::OutlineStanding;
    use crate::topic::round_documents::UnreadDocument;

    fn recognised() -> OutlineStanding {
        OutlineStanding::Recognised {
            path: "outline.md".to_owned(),
            readable: true,
        }
    }

    fn unrecognised() -> OutlineStanding {
        OutlineStanding::Unrecognised(UnreadDocument {
            document: RoundDocument::Outline,
            path: "outline.md".to_owned(),
            reason: UnrecognisedReason::NoKind,
            remedy: DocumentRemedy::AddKind,
        })
    }

    #[test]
    fn a_recognised_or_unrecognised_outline_is_present_whatever_the_findings() {
        for standing in [recognised(), unrecognised()] {
            for finding_count in [0, 2] {
                assert_eq!(
                    OutlinePresence::of(Some(&standing), finding_count),
                    OutlinePresence::Present,
                    "{standing:?} {finding_count}"
                );
            }
        }
    }

    #[test]
    fn a_set_with_no_outline_and_no_finding_is_not_yet_outlined() {
        assert_eq!(
            OutlinePresence::of(None, 0),
            OutlinePresence::NotYetOutlined
        );
    }

    #[test]
    fn a_set_with_findings_but_no_outline_is_missing_its_outline() {
        assert_eq!(
            OutlinePresence::of(None, 1),
            OutlinePresence::MissingBesideFindings
        );
    }

    #[test]
    fn each_presence_has_its_name() {
        assert_eq!(
            [
                OutlinePresence::Present,
                OutlinePresence::NotYetOutlined,
                OutlinePresence::MissingBesideFindings,
            ]
            .map(OutlinePresence::name),
            ["present", "not-yet-outlined", "missing-beside-findings"]
        );
    }
}
