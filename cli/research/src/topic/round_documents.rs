//! The brief and the outline a round is planned from, read only when each is
//! recognised, and the fix for either when it is present but unread.

use crate::topic::layout::kind::RoundDocument;
use crate::topic::recognition::UnrecognisedReason;

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum DocumentRemedy {
    FixFrontmatter,
    AddKind,
    SetKind,
    RenameTo(String),
    RemoveOrMergeInto(String),
}

impl DocumentRemedy {
    #[must_use]
    pub fn of(
        document: RoundDocument,
        reason: &UnrecognisedReason,
        exact_name_taken: bool,
    ) -> Self {
        let exact_name = || document.file_name().to_owned();
        match reason {
            UnrecognisedReason::Unparseable => Self::FixFrontmatter,
            UnrecognisedReason::NoKind => Self::AddKind,
            UnrecognisedReason::Misnamed { kind }
                if *kind == document.kind() =>
            {
                if exact_name_taken {
                    Self::RemoveOrMergeInto(exact_name())
                } else {
                    Self::RenameTo(exact_name())
                }
            }
            UnrecognisedReason::NotAMemberKind { .. }
            | UnrecognisedReason::Misplaced { .. }
            | UnrecognisedReason::Misnamed { .. }
            | UnrecognisedReason::Orphaned { .. } => Self::SetKind,
        }
    }

    #[must_use]
    pub const fn name(&self) -> &'static str {
        match self {
            Self::FixFrontmatter => "fix-frontmatter",
            Self::AddKind => "add-kind",
            Self::SetKind => "set-kind",
            Self::RenameTo(_) => "rename-to",
            Self::RemoveOrMergeInto(_) => "remove-or-merge-into",
        }
    }
}

#[cfg(test)]
mod tests {
    use super::DocumentRemedy;
    use crate::topic::layout::kind::RoundDocument;
    use crate::topic::layout::kind::TopicMemberKind;
    use crate::topic::recognition::UnrecognisedReason;

    #[test]
    fn each_reason_gives_its_document_remedy() {
        let misnamed = |kind| UnrecognisedReason::Misnamed { kind };
        for document in RoundDocument::ALL {
            let exact_name = document.file_name().to_owned();
            for (reason, exact_name_taken, remedy) in [
                (
                    UnrecognisedReason::Unparseable,
                    false,
                    DocumentRemedy::FixFrontmatter,
                ),
                (UnrecognisedReason::NoKind, false, DocumentRemedy::AddKind),
                (
                    UnrecognisedReason::NotAMemberKind {
                        kind: "bogus".to_owned(),
                    },
                    false,
                    DocumentRemedy::SetKind,
                ),
                (
                    UnrecognisedReason::Misplaced {
                        kind: TopicMemberKind::Finding,
                        directory: None,
                    },
                    false,
                    DocumentRemedy::SetKind,
                ),
                (
                    misnamed(document.kind()),
                    false,
                    DocumentRemedy::RenameTo(exact_name.clone()),
                ),
                (
                    misnamed(document.kind()),
                    true,
                    DocumentRemedy::RemoveOrMergeInto(exact_name.clone()),
                ),
                (
                    misnamed(TopicMemberKind::Synthesis),
                    false,
                    DocumentRemedy::SetKind,
                ),
                (
                    UnrecognisedReason::Orphaned {
                        finding_path: "findings/01-a-web.md".to_owned(),
                    },
                    false,
                    DocumentRemedy::SetKind,
                ),
            ] {
                assert_eq!(
                    DocumentRemedy::of(document, &reason, exact_name_taken),
                    remedy,
                    "{document:?} {reason:?} {exact_name_taken}"
                );
            }
        }
    }

    #[test]
    fn a_remedy_other_than_a_rename_is_the_same_whether_the_exact_name_is_taken(
    ) {
        for reason in [
            UnrecognisedReason::Unparseable,
            UnrecognisedReason::NoKind,
            UnrecognisedReason::Misnamed {
                kind: TopicMemberKind::Brief,
            },
        ] {
            assert_eq!(
                DocumentRemedy::of(RoundDocument::Outline, &reason, true),
                DocumentRemedy::of(RoundDocument::Outline, &reason, false),
                "{reason:?}"
            );
        }
    }

    #[test]
    fn each_remedy_has_its_name() {
        let names = [
            DocumentRemedy::FixFrontmatter,
            DocumentRemedy::AddKind,
            DocumentRemedy::SetKind,
            DocumentRemedy::RenameTo("outline.md".to_owned()),
            DocumentRemedy::RemoveOrMergeInto("outline.md".to_owned()),
        ]
        .map(|remedy| remedy.name());

        assert_eq!(
            names,
            [
                "fix-frontmatter",
                "add-kind",
                "set-kind",
                "rename-to",
                "remove-or-merge-into"
            ]
        );
    }
}
