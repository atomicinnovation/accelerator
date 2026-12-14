//! The brief and the outline a round is planned from, read only when each is
//! recognised, and the fix for either when it is present but unread.

use crate::topic::brief::BriefProfiles;
use crate::topic::layout::kind::RoundDocument;
use crate::topic::outline::Outline;
use crate::topic::recognition::Recognitions;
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

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct UnreadDocument {
    pub document: RoundDocument,
    pub path: String,
    pub reason: UnrecognisedReason,
    pub remedy: DocumentRemedy,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum OutlineText {
    Absent,
    Unreadable,
    Read(String),
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum OutlineStanding {
    Recognised {
        path: String,
        readable: bool,
    },
    Unrecognised {
        path: String,
        reason: UnrecognisedReason,
        remedy: DocumentRemedy,
    },
}

impl OutlineStanding {
    #[must_use]
    pub const fn name(&self) -> &'static str {
        match self {
            Self::Recognised { .. } => RECOGNISED,
            Self::Unrecognised { .. } => UNRECOGNISED,
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum BriefStanding {
    Recognised {
        path: String,
    },
    Unrecognised {
        path: String,
        reason: UnrecognisedReason,
        remedy: DocumentRemedy,
    },
}

impl BriefStanding {
    #[must_use]
    pub const fn name(&self) -> &'static str {
        match self {
            Self::Recognised { .. } => RECOGNISED,
            Self::Unrecognised { .. } => UNRECOGNISED,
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
    pub fn of(recognitions: &Recognitions, outline: OutlineText) -> Self {
        let recognised_brief =
            recognitions.recognised_document(RoundDocument::Brief);
        let brief_standing = recognised_brief
            .map(|brief| BriefStanding::Recognised {
                path: brief.path.clone(),
            })
            .or_else(|| {
                unread(recognitions, RoundDocument::Brief).map(|unread| {
                    BriefStanding::Unrecognised {
                        path: unread.path,
                        reason: unread.reason,
                        remedy: unread.remedy,
                    }
                })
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
                unread(recognitions, RoundDocument::Outline).map(|unread| {
                    OutlineStanding::Unrecognised {
                        path: unread.path,
                        reason: unread.reason,
                        remedy: unread.remedy,
                    }
                })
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
        let brief = match &self.brief_standing {
            Some(BriefStanding::Unrecognised {
                path,
                reason,
                remedy,
            }) => Some((RoundDocument::Brief, path, reason, remedy)),
            Some(BriefStanding::Recognised { .. }) | None => None,
        };
        let outline = match &self.outline_standing {
            Some(OutlineStanding::Unrecognised {
                path,
                reason,
                remedy,
            }) => Some((RoundDocument::Outline, path, reason, remedy)),
            Some(OutlineStanding::Recognised { .. }) | None => None,
        };
        brief
            .into_iter()
            .chain(outline)
            .map(|(document, path, reason, remedy)| UnreadDocument {
                document,
                path: path.clone(),
                reason: reason.clone(),
                remedy: remedy.clone(),
            })
            .collect()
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

/// The exact name is taken only by a member named exactly so: two present
/// members can coexist only on a case-sensitive filesystem, where nothing
/// else blocks a rename onto it.
fn unread(
    recognitions: &Recognitions,
    document: RoundDocument,
) -> Option<UnreadDocument> {
    let unrecognised = recognitions.unrecognised_document(document)?;
    let path = unrecognised.member.path.clone();
    let exact_name = document.file_name();
    let exact_name_taken = recognitions
        .members()
        .iter()
        .any(|member| member.path == exact_name && member.path != path);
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

    fn documents(members: &[Member], outline: OutlineText) -> RoundDocuments {
        RoundDocuments::of(&Recognitions::of(members), outline)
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
        let remedy = DocumentRemedy::RenameTo("brief.md".to_owned());
        assert_eq!(documents.brief_profiles().profiles(), ["web"]);
        assert_eq!(
            documents.brief_standing(),
            Some(&BriefStanding::Unrecognised {
                path: "Brief.md".to_owned(),
                reason: misnamed.clone(),
                remedy: remedy.clone(),
            })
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
            Some(&OutlineStanding::Unrecognised {
                path: "outline.md".to_owned(),
                reason: UnrecognisedReason::NoKind,
                remedy: DocumentRemedy::AddKind,
            })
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
                    DocumentRemedy::RemoveOrMergeInto(exact_name.clone())
                )],
                "{document}"
            );
            assert_eq!(
                unread_of(&[member(&variant, document)]),
                [(
                    variant.clone(),
                    DocumentRemedy::RenameTo(exact_name.clone())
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
                BriefStanding::Unrecognised {
                    path: path.clone(),
                    reason: UnrecognisedReason::NoKind,
                    remedy: DocumentRemedy::AddKind,
                }
                .name(),
                OutlineStanding::Recognised {
                    path: path.clone(),
                    readable: false,
                }
                .name(),
                OutlineStanding::Unrecognised {
                    path,
                    reason: UnrecognisedReason::NoKind,
                    remedy: DocumentRemedy::AddKind,
                }
                .name(),
            ],
            ["recognised", "unrecognised", "recognised", "unrecognised"]
        );
    }
}
