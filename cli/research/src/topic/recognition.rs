//! Which kind each member of a topic-research set is, judged by where it
//! sits and the kind it names, or why it is unrecognised.

use crate::topic::layout::entry::is_finding_entry;
use crate::topic::layout::entry::is_markdown_name;
use crate::topic::layout::entry::is_report_entry;
use crate::topic::layout::entry::LevelNoteEntry;
use crate::topic::layout::kind::TopicMemberKind;
use crate::topic::layout::BRIEF;
use crate::topic::layout::FINDINGS;
use crate::topic::layout::OUTLINE;
use crate::topic::layout::REPORTS;
use crate::topic::layout::SYNTHESIS;
use crate::topic::member::Frontmatter;
use crate::topic::member::Member;

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum UnrecognisedReason {
    Unparseable,
    NotAMemberKind {
        kind: String,
    },
    NoKind,
    Misplaced {
        kind: TopicMemberKind,
        directory: Option<String>,
    },
    Misnamed {
        kind: TopicMemberKind,
    },
    Orphaned {
        finding_path: String,
    },
}

impl UnrecognisedReason {
    #[must_use]
    pub const fn name(&self) -> &'static str {
        match self {
            Self::Unparseable => "unparseable",
            Self::NotAMemberKind { .. } => "not-member-kind",
            Self::NoKind => "no-kind",
            Self::Misplaced { .. } => "misplaced",
            Self::Misnamed { .. } => "misnamed",
            Self::Orphaned { .. } => "orphaned",
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct UnrecognisedMember<'a> {
    pub member: &'a Member,
    pub reason: &'a UnrecognisedReason,
}

type Recognition = Result<TopicMemberKind, UnrecognisedReason>;

#[derive(Debug, Clone)]
pub struct Recognitions {
    members: Vec<Member>,
    recognitions: Vec<Recognition>,
}

impl Recognitions {
    #[must_use]
    pub fn of(members: &[Member]) -> Self {
        Self {
            members: members.to_vec(),
            recognitions: members.iter().map(recognise).collect(),
        }
    }

    pub fn recognised(
        &self,
        kind: TopicMemberKind,
    ) -> impl Iterator<Item = &Member> {
        self.judged().filter_map(move |(member, recognition)| {
            (*recognition == Ok(kind)).then_some(member)
        })
    }

    #[must_use]
    pub fn unrecognised(&self) -> Vec<UnrecognisedMember<'_>> {
        let mut unrecognised: Vec<UnrecognisedMember<'_>> = self
            .judged()
            .filter_map(|(member, recognition)| {
                let reason = recognition.as_ref().err()?;
                Some(UnrecognisedMember { member, reason })
            })
            .collect();
        unrecognised.sort_by(|a, b| a.member.path.cmp(&b.member.path));
        unrecognised
    }

    #[must_use]
    pub fn members(&self) -> &[Member] {
        &self.members
    }

    fn judged(&self) -> impl Iterator<Item = (&Member, &Recognition)> {
        self.members.iter().zip(&self.recognitions)
    }
}

fn recognise(member: &Member) -> Recognition {
    let named = match &member.frontmatter {
        Frontmatter::Malformed => return Err(UnrecognisedReason::Unparseable),
        Frontmatter::Absent => None,
        Frontmatter::Parsed(fields) => fields.kind.as_deref(),
    }
    .ok_or(UnrecognisedReason::NoKind)?;
    let kind = TopicMemberKind::named(named).ok_or_else(|| {
        UnrecognisedReason::NotAMemberKind {
            kind: named.to_owned(),
        }
    })?;
    if belongs_at(kind, &member.path) {
        return Ok(kind);
    }
    let directory = member.path.split_once('/').map(|(directory, _)| directory);
    if directory == home_of(kind) {
        Err(UnrecognisedReason::Misnamed { kind })
    } else {
        Err(UnrecognisedReason::Misplaced {
            kind,
            directory: directory.map(str::to_owned),
        })
    }
}

fn belongs_at(kind: TopicMemberKind, path: &str) -> bool {
    match kind {
        TopicMemberKind::Brief => path == BRIEF,
        TopicMemberKind::Outline => path == OUTLINE,
        TopicMemberKind::Synthesis => path == SYNTHESIS,
        TopicMemberKind::Finding => {
            entry_in(FINDINGS, path).is_some_and(|name| {
                is_markdown_name(name) && is_finding_entry(name)
            })
        }
        TopicMemberKind::LevelNote => below(FINDINGS, path)
            .and_then(LevelNoteEntry::parse)
            .is_some(),
        TopicMemberKind::Report => {
            entry_in(REPORTS, path).is_some_and(|name| {
                is_markdown_name(name) && is_report_entry(name)
            })
        }
    }
}

const fn home_of(kind: TopicMemberKind) -> Option<&'static str> {
    match kind {
        TopicMemberKind::Brief
        | TopicMemberKind::Outline
        | TopicMemberKind::Synthesis => None,
        TopicMemberKind::Finding | TopicMemberKind::LevelNote => Some(FINDINGS),
        TopicMemberKind::Report => Some(REPORTS),
    }
}

fn below<'a>(directory: &str, path: &'a str) -> Option<&'a str> {
    path.strip_prefix(directory)?.strip_prefix('/')
}

fn entry_in<'a>(directory: &str, path: &'a str) -> Option<&'a str> {
    below(directory, path).filter(|name| !name.contains('/'))
}

#[cfg(test)]
mod tests {
    use super::Recognitions;
    use super::UnrecognisedReason;
    use crate::topic::layout::kind::TopicMemberKind;
    use crate::topic::member::Fields;
    use crate::topic::member::Frontmatter;
    use crate::topic::member::Member;

    fn member(path: &str, kind: &str) -> Member {
        Member {
            path: path.to_owned(),
            frontmatter: Frontmatter::Parsed(Box::new(Fields {
                kind: Some(kind.to_owned()),
                ..Fields::default()
            })),
        }
    }

    fn with_frontmatter(path: &str, frontmatter: Frontmatter) -> Member {
        Member {
            path: path.to_owned(),
            frontmatter,
        }
    }

    fn reason_of(members: &[Member], path: &str) -> Option<UnrecognisedReason> {
        Recognitions::of(members)
            .unrecognised()
            .into_iter()
            .find(|unrecognised| unrecognised.member.path == path)
            .map(|unrecognised| unrecognised.reason.clone())
    }

    fn paths<'a>(
        members: impl IntoIterator<Item = &'a Member>,
    ) -> Vec<&'a str> {
        members
            .into_iter()
            .map(|member| member.path.as_str())
            .collect()
    }

    fn a_set_of_every_kind() -> Vec<Member> {
        vec![
            member("brief.md", "brief"),
            member("outline.md", "outline"),
            member("synthesis.md", "synthesis"),
            member("findings/01-a-web.md", "finding"),
            member("findings/01-a-web.levels/1.md", "level-note"),
            member("reports/cost.md", "report"),
        ]
    }

    #[test]
    fn each_kind_belongs_at_its_place_in_the_layout() {
        let members = a_set_of_every_kind();
        let recognitions = Recognitions::of(&members);

        for (kind, path) in TopicMemberKind::ALL.iter().zip(paths(&members)) {
            assert_eq!(
                paths(recognitions.recognised(*kind)),
                [path],
                "{kind:?}"
            );
        }
        assert!(recognitions.unrecognised().is_empty());
    }

    #[test]
    fn every_unrecognised_member_gets_its_own_reason() {
        let misplaced = |kind, directory: Option<&str>| {
            Some(UnrecognisedReason::Misplaced {
                kind,
                directory: directory.map(str::to_owned),
            })
        };
        for (member, reason) in [
            (
                with_frontmatter("brief.md", Frontmatter::Malformed),
                Some(UnrecognisedReason::Unparseable),
            ),
            (
                member("brief.md", "manifest"),
                Some(UnrecognisedReason::NotAMemberKind {
                    kind: "manifest".to_owned(),
                }),
            ),
            (
                member("brief.md", "bogus"),
                Some(UnrecognisedReason::NotAMemberKind {
                    kind: "bogus".to_owned(),
                }),
            ),
            (
                with_frontmatter(
                    "brief.md",
                    Frontmatter::Parsed(Box::default()),
                ),
                Some(UnrecognisedReason::NoKind),
            ),
            (
                with_frontmatter("brief.md", Frontmatter::Absent),
                Some(UnrecognisedReason::NoKind),
            ),
            (
                member("reports/01-a-web.md", "finding"),
                misplaced(TopicMemberKind::Finding, Some("reports")),
            ),
            (
                member("brief.md", "report"),
                misplaced(TopicMemberKind::Report, None),
            ),
            (
                member("findings/outline.md", "outline"),
                misplaced(TopicMemberKind::Outline, Some("findings")),
            ),
        ] {
            let path = member.path.clone();

            assert_eq!(reason_of(&[member], &path), reason, "{path:?}");
        }
    }

    #[test]
    fn a_name_its_kind_does_not_accept_is_misnamed() {
        let finding = member("findings/01-a-web.md", "finding");
        for (member, kind) in [
            (
                member("findings/notes.md", "finding"),
                TopicMemberKind::Finding,
            ),
            (
                member("findings/n.md", "level-note"),
                TopicMemberKind::LevelNote,
            ),
            (
                member("findings/01-a-web.levels/2.md", "level-note"),
                TopicMemberKind::LevelNote,
            ),
            (member("brief.md", "outline"), TopicMemberKind::Outline),
            (member("outline.MD", "outline"), TopicMemberKind::Outline),
            (
                member("findings/01-a-web.MD", "finding"),
                TopicMemberKind::Finding,
            ),
            (member("reports/cost.MD", "report"), TopicMemberKind::Report),
            (
                member("reports/sub/cost.md", "report"),
                TopicMemberKind::Report,
            ),
        ] {
            let path = member.path.clone();

            assert_eq!(
                reason_of(&[finding.clone(), member], &path),
                Some(UnrecognisedReason::Misnamed { kind }),
                "{path:?}"
            );
        }
    }

    #[test]
    fn unrecognised_members_are_listed_by_path() {
        let members = vec![
            member("reports/b.md", "bogus"),
            member("findings/a.md", "bogus"),
            member("brief.md", "bogus"),
        ];

        let recognitions = Recognitions::of(&members);

        assert_eq!(
            paths(
                recognitions
                    .unrecognised()
                    .iter()
                    .map(|unrecognised| unrecognised.member)
            ),
            ["brief.md", "findings/a.md", "reports/b.md"]
        );
    }

    #[test]
    fn recognitions_keep_every_member_they_were_given() {
        let mut members = a_set_of_every_kind();
        members.push(member("notes.md", "bogus"));

        assert_eq!(Recognitions::of(&members).members(), members.as_slice());
    }

    #[test]
    fn each_reason_has_its_name() {
        let names = [
            UnrecognisedReason::Unparseable,
            UnrecognisedReason::NotAMemberKind {
                kind: "bogus".to_owned(),
            },
            UnrecognisedReason::NoKind,
            UnrecognisedReason::Misplaced {
                kind: TopicMemberKind::Finding,
                directory: None,
            },
            UnrecognisedReason::Misnamed {
                kind: TopicMemberKind::Finding,
            },
            UnrecognisedReason::Orphaned {
                finding_path: "findings/01-a-web.md".to_owned(),
            },
        ]
        .map(|reason| reason.name());

        assert_eq!(
            names,
            [
                "unparseable",
                "not-member-kind",
                "no-kind",
                "misplaced",
                "misnamed",
                "orphaned"
            ]
        );
    }
}
