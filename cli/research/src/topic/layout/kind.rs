//! The kinds of document a topic-research set holds as members, and the two
//! a round is planned from.

use crate::topic::layout::BRIEF;
use crate::topic::layout::FINDINGS;
use crate::topic::layout::OUTLINE;
use crate::topic::layout::REPORTS;

/// The kind a set's root document records; the manifest is no member kind.
pub const MANIFEST_KIND: &str = "manifest";

#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub enum TopicMemberKind {
    Brief,
    Outline,
    Synthesis,
    Finding,
    LevelNote,
    Report,
}

impl TopicMemberKind {
    pub const ALL: [Self; 6] = [
        Self::Brief,
        Self::Outline,
        Self::Synthesis,
        Self::Finding,
        Self::LevelNote,
        Self::Report,
    ];

    #[must_use]
    pub const fn home(self) -> Option<&'static str> {
        match self {
            Self::Brief | Self::Outline | Self::Synthesis => None,
            Self::Finding | Self::LevelNote => Some(FINDINGS),
            Self::Report => Some(REPORTS),
        }
    }

    #[must_use]
    pub const fn name(self) -> &'static str {
        match self {
            Self::Brief => "brief",
            Self::Outline => "outline",
            Self::Synthesis => "synthesis",
            Self::Finding => "finding",
            Self::LevelNote => "level-note",
            Self::Report => "report",
        }
    }

    #[must_use]
    pub fn named(name: &str) -> Option<Self> {
        Self::ALL.into_iter().find(|kind| kind.name() == name)
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub enum RoundDocument {
    Brief,
    Outline,
}

impl RoundDocument {
    pub const ALL: [Self; 2] = [Self::Brief, Self::Outline];

    #[must_use]
    pub const fn kind(self) -> TopicMemberKind {
        match self {
            Self::Brief => TopicMemberKind::Brief,
            Self::Outline => TopicMemberKind::Outline,
        }
    }

    #[must_use]
    pub const fn name(self) -> &'static str {
        self.kind().name()
    }

    /// Present at its name in any letter case, so a case-variant document is
    /// named rather than silently read around.
    #[must_use]
    pub const fn is_present_as(self, entry_name: &str) -> bool {
        entry_name.eq_ignore_ascii_case(self.file_name())
    }

    #[must_use]
    pub const fn file_name(self) -> &'static str {
        match self {
            Self::Brief => BRIEF,
            Self::Outline => OUTLINE,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::RoundDocument;
    use super::TopicMemberKind;
    use super::MANIFEST_KIND;

    #[test]
    fn each_kind_has_its_home_directory_or_the_top_level() {
        let homes: Vec<Option<&str>> = TopicMemberKind::ALL
            .iter()
            .map(|kind| kind.home())
            .collect();

        assert_eq!(
            homes,
            [
                None,
                None,
                None,
                Some("findings"),
                Some("findings"),
                Some("reports")
            ]
        );
    }

    #[test]
    fn each_kind_has_its_name_and_is_named_by_it() {
        let names: Vec<&str> = TopicMemberKind::ALL
            .iter()
            .map(|kind| kind.name())
            .collect();

        assert_eq!(
            names,
            [
                "brief",
                "outline",
                "synthesis",
                "finding",
                "level-note",
                "report"
            ]
        );
        for kind in TopicMemberKind::ALL {
            assert_eq!(TopicMemberKind::named(kind.name()), Some(kind));
        }
    }

    #[test]
    fn the_manifest_and_any_other_name_are_no_member_kind() {
        assert_eq!(MANIFEST_KIND, "manifest");
        for name in [MANIFEST_KIND, "bogus", "Finding", ""] {
            assert_eq!(TopicMemberKind::named(name), None, "{name:?}");
        }
    }

    #[test]
    fn each_round_document_has_its_kind_and_name() {
        assert_eq!(
            RoundDocument::ALL.map(RoundDocument::kind),
            [TopicMemberKind::Brief, TopicMemberKind::Outline]
        );
        assert_eq!(
            RoundDocument::ALL.map(RoundDocument::name),
            ["brief", "outline"]
        );
    }

    #[test]
    fn a_round_document_is_present_at_its_name_in_any_letter_case() {
        for name in ["outline.md", "outline.MD", "Outline.md", "OUTLINE.MD"] {
            assert!(RoundDocument::Outline.is_present_as(name), "{name:?}");
        }
        for name in ["outlines.md", "outline.txt", ".outline.md", "brief.md"] {
            assert!(!RoundDocument::Outline.is_present_as(name), "{name:?}");
        }
        assert!(RoundDocument::Brief.is_present_as("Brief.MD"));
    }
}
