//! The brief and the outline a round is planned from, read only when each is
//! recognised, and the fix for either when it is present but unread.

use crate::topic::brief::BriefProfiles;
use crate::topic::layout::entry::NameRemedy;
use crate::topic::layout::kind::RoundDocument;
use crate::topic::layout::kind::TopicMemberKind;
use crate::topic::outline::Outline;
use crate::topic::recognition::Recognitions;
use crate::topic::recognition::UnrecognisedReason;

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum DocumentRemedy {
    FixFrontmatter,
    AddKind,
    SetKind,
    Name(NameRemedy),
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
                Self::Name(NameRemedy::of(exact_name(), exact_name_taken))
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
            Self::Name(remedy) => remedy.name(),
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct UnreadDocument {
    pub document: RoundDocument,
    pub path: String,
    pub reason: UnrecognisedReason,
    pub remedy: DocumentRemedy,
}

impl UnreadDocument {
    #[must_use]
    pub fn cause(&self) -> String {
        let has_kind = |kind: &str| format!("it has kind '{kind}'");
        match &self.reason {
            UnrecognisedReason::Unparseable => {
                "its frontmatter cannot be parsed".to_owned()
            }
            UnrecognisedReason::NoKind => "it names no kind".to_owned(),
            UnrecognisedReason::NotAMemberKind { kind } => has_kind(kind),
            UnrecognisedReason::Misnamed { kind }
                if *kind == self.document.kind() =>
            {
                format!("it is not named exactly {}", self.document.file_name())
            }
            UnrecognisedReason::Misplaced { kind, .. }
            | UnrecognisedReason::Misnamed { kind } => has_kind(kind.name()),
            UnrecognisedReason::Orphaned { .. } => {
                has_kind(TopicMemberKind::LevelNote.name())
            }
        }
    }

    #[must_use]
    pub fn fix(&self) -> String {
        let document = self.document.name();
        match &self.remedy {
            DocumentRemedy::FixFrontmatter => "fix its frontmatter".to_owned(),
            DocumentRemedy::AddKind => {
                format!("add 'kind: {document}' to its frontmatter")
            }
            DocumentRemedy::SetKind => format!("set 'kind' to '{document}'"),
            DocumentRemedy::Name(remedy) => remedy.fix(),
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum OutlineText {
    Absent,
    Unreadable,
    Read(String),
}

impl OutlineText {
    #[must_use]
    pub fn path_to_read(recognitions: &Recognitions) -> Option<&str> {
        recognitions
            .recognised_document(RoundDocument::Outline)
            .map(|outline| outline.path.as_str())
    }

    pub fn read(
        recognitions: &Recognitions,
        reader: impl FnOnce(&str) -> Self,
    ) -> Self {
        Self::path_to_read(recognitions).map_or(Self::Absent, reader)
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum OutlineStanding {
    Recognised { path: String, readable: bool },
    Unrecognised(UnreadDocument),
}

impl OutlineStanding {
    #[must_use]
    pub const fn name(&self) -> &'static str {
        match self {
            Self::Recognised { .. } => RECOGNISED,
            Self::Unrecognised(_) => UNRECOGNISED,
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum BriefStanding {
    Recognised { path: String },
    Unrecognised(UnreadDocument),
}

impl BriefStanding {
    #[must_use]
    pub const fn name(&self) -> &'static str {
        match self {
            Self::Recognised { .. } => RECOGNISED,
            Self::Unrecognised(_) => UNRECOGNISED,
        }
    }
}

const RECOGNISED: &str = "recognised";
const UNRECOGNISED: &str = "unrecognised";

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct RoundDocuments {
    brief_profiles: BriefProfiles,
    outline: Outline,
    brief_standing: Option<BriefStanding>,
    outline_standing: Option<OutlineStanding>,
}

impl RoundDocuments {
    #[must_use]
    pub fn of(
        recognitions: &Recognitions,
        outline: OutlineText,
        root_names: &[String],
    ) -> Self {
        let recognised_brief =
            recognitions.recognised_document(RoundDocument::Brief);
        let brief_standing = recognised_brief
            .map(|brief| BriefStanding::Recognised {
                path: brief.path.clone(),
            })
            .or_else(|| {
                unread(recognitions, RoundDocument::Brief, root_names)
                    .map(BriefStanding::Unrecognised)
            });
        let recognised_outline =
            recognitions.recognised_document(RoundDocument::Outline);
        let (outline, readable) = recognised_outline.map_or_else(
            || (Outline::default(), false),
            |_| read_outline(outline),
        );
        let outline_standing = recognised_outline
            .map(|recognised| OutlineStanding::Recognised {
                path: recognised.path.clone(),
                readable,
            })
            .or_else(|| {
                unread(recognitions, RoundDocument::Outline, root_names)
                    .map(OutlineStanding::Unrecognised)
            });
        Self {
            brief_profiles: BriefProfiles::read(recognised_brief),
            outline,
            brief_standing,
            outline_standing,
        }
    }

    #[must_use]
    pub const fn brief_profiles(&self) -> &BriefProfiles {
        &self.brief_profiles
    }

    #[must_use]
    pub const fn outline(&self) -> &Outline {
        &self.outline
    }

    #[must_use]
    pub const fn brief_standing(&self) -> Option<&BriefStanding> {
        self.brief_standing.as_ref()
    }

    #[must_use]
    pub const fn outline_standing(&self) -> Option<&OutlineStanding> {
        self.outline_standing.as_ref()
    }

    #[must_use]
    pub fn unread(&self) -> Vec<UnreadDocument> {
        let brief =
            self.brief_standing
                .iter()
                .filter_map(|standing| match standing {
                    BriefStanding::Unrecognised(unread) => Some(unread),
                    BriefStanding::Recognised { .. } => None,
                });
        let outline =
            self.outline_standing.iter().filter_map(
                |standing| match standing {
                    OutlineStanding::Unrecognised(unread) => Some(unread),
                    OutlineStanding::Recognised { .. } => None,
                },
            );
        brief.chain(outline).cloned().collect()
    }
}

fn read_outline(text: OutlineText) -> (Outline, bool) {
    match text {
        OutlineText::Read(text) => (Outline::parse(&text), true),
        OutlineText::Absent | OutlineText::Unreadable => {
            (Outline::default(), false)
        }
    }
}

/// `root_names` are the set root's entries, directories included, as its
/// own listing names them: a path probe on a case-insensitive volume would
/// answer for the entry itself.
fn unread(
    recognitions: &Recognitions,
    document: RoundDocument,
    root_names: &[String],
) -> Option<UnreadDocument> {
    let unrecognised = recognitions.unrecognised_document(document)?;
    let path = unrecognised.member.path.clone();
    let exact_name = document.file_name();
    let exact_name_taken = root_names
        .iter()
        .any(|name| name == exact_name && *name != path);
    Some(UnreadDocument {
        document,
        remedy: DocumentRemedy::of(
            document,
            unrecognised.reason,
            exact_name_taken,
        ),
        reason: unrecognised.reason.clone(),
        path,
    })
}

#[cfg(test)]
mod tests {
    use super::BriefStanding;
    use super::DocumentRemedy;
    use super::OutlineStanding;
    use super::OutlineText;
    use super::RoundDocuments;
    use super::UnreadDocument;
    use crate::topic::layout::entry::NameRemedy;
    use crate::topic::layout::kind::RoundDocument;
    use crate::topic::layout::kind::TopicMemberKind;
    use crate::topic::member::Fields;
    use crate::topic::member::Frontmatter;
    use crate::topic::member::Member;
    use crate::topic::recognition::Recognitions;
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
                    DocumentRemedy::Name(NameRemedy::RenameTo(
                        exact_name.clone(),
                    )),
                ),
                (
                    misnamed(document.kind()),
                    true,
                    DocumentRemedy::Name(NameRemedy::RemoveOrMergeInto(
                        exact_name.clone(),
                    )),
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
            DocumentRemedy::Name(NameRemedy::RenameTo("outline.md".to_owned())),
            DocumentRemedy::Name(NameRemedy::RemoveOrMergeInto(
                "outline.md".to_owned(),
            )),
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

    fn member(path: &str, kind: &str) -> Member {
        Member {
            path: path.to_owned(),
            frontmatter: Frontmatter::Parsed(Box::new(Fields {
                kind: Some(kind.to_owned()),
                ..Fields::default()
            })),
        }
    }

    fn brief_listing(profiles: &[&str]) -> Member {
        Member {
            path: "brief.md".to_owned(),
            frontmatter: Frontmatter::Parsed(Box::new(Fields {
                kind: Some("brief".to_owned()),
                source_profiles: Some(
                    profiles
                        .iter()
                        .map(|&profile| profile.to_owned())
                        .collect(),
                ),
                ..Fields::default()
            })),
        }
    }

    fn kindless(path: &str) -> Member {
        Member {
            path: path.to_owned(),
            frontmatter: Frontmatter::Parsed(Box::default()),
        }
    }

    const OUTLINE_TEXT: &str = "---\nkind: outline\n---\n\n- [ ] A?\n";

    #[test]
    fn only_a_recognised_outline_is_read() {
        let recognised = Recognitions::of(&[member("outline.md", "outline")]);
        let unrecognised = Recognitions::of(&[kindless("outline.md")]);

        assert_eq!(OutlineText::path_to_read(&recognised), Some("outline.md"));
        assert_eq!(OutlineText::read(&recognised, read), read("outline.md"));
        assert_eq!(OutlineText::path_to_read(&unrecognised), None);
        assert_eq!(
            OutlineText::read(&unrecognised, |_| OutlineText::Unreadable),
            OutlineText::Absent
        );
    }

    fn documents(members: &[Member], outline: OutlineText) -> RoundDocuments {
        let root_names: Vec<String> =
            members.iter().map(|member| member.path.clone()).collect();
        RoundDocuments::of(&Recognitions::of(members), outline, &root_names)
    }

    fn read(text: &str) -> OutlineText {
        OutlineText::Read(text.to_owned())
    }

    fn questions(documents: &RoundDocuments) -> Vec<&str> {
        documents
            .outline()
            .items
            .iter()
            .map(|item| item.question.as_str())
            .collect()
    }

    #[test]
    fn a_recognised_brief_and_outline_are_read_and_nothing_is_unread() {
        let documents = documents(
            &[
                brief_listing(&["openalex"]),
                member("outline.md", "outline"),
            ],
            read(OUTLINE_TEXT),
        );

        assert_eq!(documents.brief_profiles().profiles(), ["openalex"]);
        assert_eq!(questions(&documents), ["A?"]);
        assert_eq!(
            documents.brief_standing(),
            Some(&BriefStanding::Recognised {
                path: "brief.md".to_owned()
            })
        );
        assert_eq!(
            documents.outline_standing(),
            Some(&OutlineStanding::Recognised {
                path: "outline.md".to_owned(),
                readable: true,
            })
        );
        assert!(documents.unread().is_empty());
    }

    #[test]
    fn a_missing_brief_or_outline_reads_as_absent_and_nothing_is_unread() {
        let documents = documents(
            &[member("findings/01-a-web.md", "finding")],
            OutlineText::Absent,
        );

        assert_eq!(documents.brief_profiles().profiles(), ["web"]);
        assert!(questions(&documents).is_empty());
        assert_eq!(documents.brief_standing(), None);
        assert_eq!(documents.outline_standing(), None);
        assert!(documents.unread().is_empty());
    }

    #[test]
    fn an_unrecognised_brief_lists_only_web_and_is_unread_as_the_brief() {
        let mut brief = brief_listing(&["openalex"]);
        brief.path = "Brief.md".to_owned();

        let documents = documents(&[brief], OutlineText::Absent);

        let misnamed = UnrecognisedReason::Misnamed {
            kind: TopicMemberKind::Brief,
        };
        let remedy =
            DocumentRemedy::Name(NameRemedy::RenameTo("brief.md".to_owned()));
        assert_eq!(documents.brief_profiles().profiles(), ["web"]);
        assert_eq!(
            documents.brief_standing(),
            Some(&BriefStanding::Unrecognised(UnreadDocument {
                document: RoundDocument::Brief,
                path: "Brief.md".to_owned(),
                reason: misnamed.clone(),
                remedy: remedy.clone(),
            }))
        );
        assert_eq!(
            documents.unread(),
            [UnreadDocument {
                document: RoundDocument::Brief,
                path: "Brief.md".to_owned(),
                reason: misnamed,
                remedy,
            }]
        );
    }

    #[test]
    fn an_unrecognised_outline_plans_no_item_even_with_text_and_is_unread_as_the_outline(
    ) {
        let documents =
            documents(&[kindless("outline.md")], read(OUTLINE_TEXT));

        assert!(questions(&documents).is_empty());
        assert_eq!(
            documents.outline_standing(),
            Some(&OutlineStanding::Unrecognised(UnreadDocument {
                document: RoundDocument::Outline,
                path: "outline.md".to_owned(),
                reason: UnrecognisedReason::NoKind,
                remedy: DocumentRemedy::AddKind,
            }))
        );
        assert_eq!(
            documents.unread(),
            [UnreadDocument {
                document: RoundDocument::Outline,
                path: "outline.md".to_owned(),
                reason: UnrecognisedReason::NoKind,
                remedy: DocumentRemedy::AddKind,
            }]
        );
    }

    #[test]
    fn outline_text_without_a_recognised_outline_is_ignored() {
        let documents = documents(&[], read(OUTLINE_TEXT));

        assert!(questions(&documents).is_empty());
        assert_eq!(documents.outline_standing(), None);
    }

    #[test]
    fn a_recognised_outline_without_text_is_unreadable() {
        for text in [OutlineText::Absent, OutlineText::Unreadable] {
            let documents =
                documents(&[member("outline.md", "outline")], text.clone());

            assert!(questions(&documents).is_empty(), "{text:?}");
            assert_eq!(
                documents.outline_standing(),
                Some(&OutlineStanding::Recognised {
                    path: "outline.md".to_owned(),
                    readable: false,
                }),
                "{text:?}"
            );
            assert!(documents.unread().is_empty(), "{text:?}");
        }
    }

    #[test]
    fn a_recognised_outline_s_items_keep_their_line_in_the_whole_file() {
        let documents =
            documents(&[member("outline.md", "outline")], read(OUTLINE_TEXT));

        let lines: Vec<usize> = documents
            .outline()
            .items
            .iter()
            .map(|item| item.line)
            .collect();
        assert_eq!(lines, [5]);
    }

    fn unread_of(members: &[Member]) -> Vec<(String, DocumentRemedy)> {
        documents(members, OutlineText::Absent)
            .unread()
            .into_iter()
            .map(|unread| (unread.path, unread.remedy))
            .collect()
    }

    #[test]
    fn an_unread_document_whose_exact_name_is_taken_is_to_be_removed_or_merged()
    {
        for (document, other) in [("outline", "brief"), ("brief", "outline")] {
            let exact_name = format!("{document}.md");
            let variant = format!("{document}.MD");

            assert_eq!(
                unread_of(&[
                    member(&variant, document),
                    member(&exact_name, other),
                ]),
                [(
                    variant.clone(),
                    DocumentRemedy::Name(NameRemedy::RemoveOrMergeInto(
                        exact_name.clone()
                    ))
                )],
                "{document}"
            );
            assert_eq!(
                unread_of(&[member(&variant, document)]),
                [(
                    variant.clone(),
                    DocumentRemedy::Name(NameRemedy::RenameTo(
                        exact_name.clone()
                    ))
                )],
                "{document}"
            );
        }
    }

    #[test]
    fn each_standing_has_its_name() {
        let path = "outline.md".to_owned();
        assert_eq!(
            [
                BriefStanding::Recognised { path: path.clone() }.name(),
                BriefStanding::Unrecognised(UnreadDocument {
                    document: RoundDocument::Brief,
                    path: path.clone(),
                    reason: UnrecognisedReason::NoKind,
                    remedy: DocumentRemedy::AddKind,
                })
                .name(),
                OutlineStanding::Recognised {
                    path: path.clone(),
                    readable: false,
                }
                .name(),
                OutlineStanding::Unrecognised(UnreadDocument {
                    document: RoundDocument::Outline,
                    path,
                    reason: UnrecognisedReason::NoKind,
                    remedy: DocumentRemedy::AddKind,
                })
                .name(),
            ],
            ["recognised", "unrecognised", "recognised", "unrecognised"]
        );
    }

    #[test]
    fn each_unread_document_names_its_cause_and_its_fix() {
        for document in RoundDocument::ALL {
            let named = document.name();
            let kind = |kind: &str| format!("it has kind '{kind}'");
            let set_kind = format!("set 'kind' to '{named}'");
            let not_exact = format!("it is not named exactly {named}.md");
            let misnamed = |kind| UnrecognisedReason::Misnamed { kind };
            for (reason, exact_name_taken, cause, fix) in [
                (
                    UnrecognisedReason::Unparseable,
                    false,
                    "its frontmatter cannot be parsed".to_owned(),
                    "fix its frontmatter".to_owned(),
                ),
                (
                    UnrecognisedReason::NoKind,
                    false,
                    "it names no kind".to_owned(),
                    format!("add 'kind: {named}' to its frontmatter"),
                ),
                (
                    UnrecognisedReason::NotAMemberKind {
                        kind: "bogus".to_owned(),
                    },
                    false,
                    kind("bogus"),
                    set_kind.clone(),
                ),
                (
                    UnrecognisedReason::Misplaced {
                        kind: TopicMemberKind::Report,
                        directory: None,
                    },
                    false,
                    kind("report"),
                    set_kind.clone(),
                ),
                (
                    misnamed(document.kind()),
                    false,
                    not_exact.clone(),
                    format!("rename it to {named}.md"),
                ),
                (
                    misnamed(document.kind()),
                    true,
                    not_exact.clone(),
                    format!("remove it or merge it into {named}.md"),
                ),
                (
                    misnamed(TopicMemberKind::Synthesis),
                    false,
                    kind("synthesis"),
                    set_kind.clone(),
                ),
                (
                    UnrecognisedReason::Orphaned {
                        finding_path: "findings/01-a-web.md".to_owned(),
                    },
                    false,
                    kind("level-note"),
                    set_kind.clone(),
                ),
            ] {
                let unread = UnreadDocument {
                    document,
                    path: "X.md".to_owned(),
                    remedy: DocumentRemedy::of(
                        document,
                        &reason,
                        exact_name_taken,
                    ),
                    reason: reason.clone(),
                };

                assert_eq!(unread.cause(), cause, "{document:?} {reason:?}");
                assert_eq!(unread.fix(), fix, "{document:?} {reason:?}");
            }
        }
    }
}
