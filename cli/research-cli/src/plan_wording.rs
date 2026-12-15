//! How a round plan's warnings, trims, skipped pairs, held-back items and
//! refused notes read to whoever runs `conduct`, `ask` or `report`.

use std::path::Path;

use config::TemplateFallback;
use research::conduct::template::ConductTemplate;
use research::topic::evidence::NoteRejection;
use research::topic::layout::entry::ExtensionRemedy;
use research::topic::layout::entry::MisnamedExtension;
use research::topic::layout::kind::TopicMemberKind;
use research::topic::outline::DEFAULT_PROFILE;
use research::topic::plan::ConductStop;
use research::topic::plan::HoldBack;
use research::topic::plan::Skip;
use research::topic::plan::SkipReason;
use research::topic::plan::Warning;
use research::topic::question::PlainQuestionRule;
use research::topic::question::LONGEST_PLAIN_QUESTION;
use research::topic::recognition::UnrecognisedReason;
use research::topic::round_documents::DocumentRemedy;
use research::topic::round_documents::UnreadDocument;
use research::topic::tree::Trim;

const NO_INDEX_LEFT: &str = "no finding index is left to allocate to";

pub fn warning(warning: &Warning) -> String {
    match warning {
        Warning::UnseparatedProfiles { line } => format!(
            "outline line {line} names 'profiles:' without a '—', '–', or \
             '--' separator before it, so it is researched on the web"
        ),
        Warning::UnmatchedFinding { name, question } => format!(
            "finding {name} answers '{question}', which no outline item asks"
        ),
        Warning::IndexesExhausted { question } => {
            format!("{NO_INDEX_LEFT} '{question}', so it is not planned")
        }
        Warning::UnallocatableProfile { name } => format!(
            "profile '{name}' has a name outside [a-z0-9-], so no finding \
             can be named for it and it is not offered"
        ),
    }
}

pub fn trim(trim: &Trim) -> String {
    format!(
        "level note {}.levels/{} records {} follow-ups, over its cap of {}; \
         trimmed {}",
        trim.at.stem,
        trim.at.lineage,
        trim.recorded,
        trim.cap,
        trim.trimmed()
    )
}

pub fn hold_back_reasons(hold_back: &HoldBack) -> Vec<String> {
    match hold_back {
        HoldBack::Skipped(skips) => skips.iter().map(skip_reason).collect(),
        HoldBack::IndexesExhausted => vec![format!("{NO_INDEX_LEFT} it")],
    }
}

pub fn hold_back_recoveries(hold_back: &HoldBack) -> Vec<String> {
    let recoveries = match hold_back {
        HoldBack::Skipped(skips) => skips.iter().map(skip_recovery).collect(),
        HoldBack::IndexesExhausted => vec![
            "Remove or renumber the finding or .levels/ tree that claims the \
             highest index, so an index is left to allocate."
                .to_owned(),
        ],
    };
    recoveries
        .into_iter()
        .fold(Vec::new(), |mut distinct, recovery| {
            if !distinct.contains(&recovery) {
                distinct.push(recovery);
            }
            distinct
        })
}

fn skip_recovery(skip: &Skip) -> String {
    let profile = &skip.pair.profile;
    match skip.reason {
        SkipReason::NotInBrief => format!(
            "Add '{profile}' to the brief's source_profiles, or fix its name \
             in the outline."
        ),
        SkipReason::NotInstalled => format!(
            "Install the '{profile}-profile' skill, or name an installed \
             profile in the outline."
        ),
    }
}

pub fn skip_reason(skip: &Skip) -> String {
    let profile = &skip.pair.profile;
    match skip.reason {
        SkipReason::NotInBrief => {
            format!("'{profile}' is not in the brief's source_profiles")
        }
        SkipReason::NotInstalled => {
            format!("no '{profile}-profile' skill is installed")
        }
    }
}

pub fn rejection(rejection: &NoteRejection) -> String {
    match rejection {
        NoteRejection::FailsValidation { code, field: None } => {
            format!("fails validation: {code}")
        }
        NoteRejection::FailsValidation {
            code,
            field: Some(field),
        } => format!("fails validation: {code} on {field}"),
        NoteRejection::WrongKind => "kind is not level-note".to_owned(),
        NoteRejection::LevelDisagreesWithLineage => {
            "level does not match its lineage".to_owned()
        }
        NoteRejection::MissingQuestion => "question is missing".to_owned(),
        NoteRejection::MalformedFollowUps => {
            "follow_ups is not a list of questions".to_owned()
        }
        NoteRejection::NotAPlainQuestion { follow_up, rule } => {
            let breach = match rule {
                PlainQuestionRule::TooLong => format!(
                    "is longer than {LONGEST_PLAIN_QUESTION} characters"
                ),
                PlainQuestionRule::HiddenCharacter => {
                    "contains a hidden or control character".to_owned()
                }
                PlainQuestionRule::Link => {
                    "contains a link or host name".to_owned()
                }
            };
            format!("follow-up {follow_up} {breach}")
        }
        NoteRejection::QuestionDisagreesWithCandidate => {
            "answers a different question from its node".to_owned()
        }
    }
}

pub fn template_fallback(
    template: ConductTemplate,
    fallback: &TemplateFallback,
) -> String {
    format!(
        "{}: configured template path '{}' not found, falling back to \
         defaults",
        template.name(),
        fallback.configured.display()
    )
}

const NOT_LOWER_CASE_MD: &str = "not lower-case .md";
pub const RE_RUN_CONDUCT: &str = "then re-run conduct";
pub const RE_RUN: &str = "then re-run";

/// Names the document by `path`: set-relative in a warning or the gate's
/// message, absolute in a coded error.
pub fn unread_message(unread: &UnreadDocument, path: &str) -> String {
    format!("{path} was not read: {}", unread_cause(unread))
}

fn unread_cause(unread: &UnreadDocument) -> String {
    let has_kind = |kind: &str| format!("it has kind '{kind}'");
    match &unread.reason {
        UnrecognisedReason::Unparseable => {
            "its frontmatter cannot be parsed".to_owned()
        }
        UnrecognisedReason::NoKind => "it names no kind".to_owned(),
        UnrecognisedReason::NotAMemberKind { kind } => has_kind(kind),
        UnrecognisedReason::Misnamed { kind }
            if *kind == unread.document.kind() =>
        {
            format!("it is not named exactly {}", unread.document.file_name())
        }
        UnrecognisedReason::Misplaced { kind, .. }
        | UnrecognisedReason::Misnamed { kind } => has_kind(kind.name()),
        UnrecognisedReason::Orphaned { .. } => {
            has_kind(TopicMemberKind::LevelNote.name())
        }
    }
}

pub fn unread_fix(unread: &UnreadDocument) -> String {
    let document = unread.document.name();
    match &unread.remedy {
        DocumentRemedy::FixFrontmatter => "fix its frontmatter".to_owned(),
        DocumentRemedy::AddKind => {
            format!("add 'kind: {document}' to its frontmatter")
        }
        DocumentRemedy::SetKind => format!("set 'kind' to '{document}'"),
        DocumentRemedy::RenameTo(name) => renamed_to(name),
        DocumentRemedy::RemoveOrMergeInto(name) => removed_or_merged_into(name),
    }
}

pub fn outline_not_read(unread: &UnreadDocument, set_root: &Path) -> String {
    let path = set_root.join(&unread.path);
    format!(
        "E_TOPIC_RESEARCH_OUTLINE_NOT_READ: {}; {}, {RE_RUN_CONDUCT}",
        unread_message(unread, &path.to_string_lossy()),
        unread_fix(unread)
    )
}

pub fn unread_brief(unread: &UnreadDocument) -> String {
    format!(
        "{}, so only {DEFAULT_PROFILE} is researched, and ask and report \
         will refuse until it is fixed; {}",
        unread_message(unread, &unread.path),
        unread_fix(unread)
    )
}

pub fn misnamed_extensions(
    misnamed: &[MisnamedExtension],
    set_root: &Path,
    re_run: &str,
) -> String {
    let absolute = |entry: &MisnamedExtension| {
        set_root.join(entry.path()).to_string_lossy().into_owned()
    };
    if let [entry] = misnamed {
        return format!(
            "E_TOPIC_RESEARCH_MISNAMED_EXTENSION: {} has an extension that is \
             {NOT_LOWER_CASE_MD} and was not read; {}, {re_run}",
            absolute(entry),
            extension_fix(entry.remedy())
        );
    }
    let entries: Vec<String> = misnamed
        .iter()
        .map(|entry| {
            format!("{}, {}", absolute(entry), extension_fix(entry.remedy()))
        })
        .collect();
    format!(
        "E_TOPIC_RESEARCH_MISNAMED_EXTENSION: entries whose extension is \
         {NOT_LOWER_CASE_MD} were not read: {}; {re_run}",
        entries.join("; ")
    )
}

pub fn conduct_stop(stop: &ConductStop, set_root: &Path) -> String {
    match stop {
        ConductStop::OutlineNotRead(unread) => {
            outline_not_read(unread, set_root)
        }
        ConductStop::MisnamedExtensions(misnamed) => {
            misnamed_extensions(misnamed, set_root, RE_RUN_CONDUCT)
        }
    }
}

fn extension_fix(remedy: &ExtensionRemedy) -> String {
    match remedy {
        ExtensionRemedy::RenameTo(name) => renamed_to(name),
        ExtensionRemedy::RemoveOrMergeInto(name) => {
            removed_or_merged_into(name)
        }
    }
}

fn renamed_to(name: &str) -> String {
    format!("rename it to {name}")
}

fn removed_or_merged_into(name: &str) -> String {
    format!("remove it or merge it into {name}")
}

#[cfg(test)]
#[allow(clippy::expect_used)]
mod tests {
    use std::num::NonZeroUsize;
    use std::path::Path;

    use research::topic::evidence::NoteRejection;
    use research::topic::layout::entry::MisnamedExtension;
    use research::topic::layout::kind::RoundDocument;
    use research::topic::layout::kind::TopicMemberKind;
    use research::topic::layout::lineage::Lineage;
    use research::topic::layout::note_ref::NoteRef;
    use research::topic::layout::stem::Stem;
    use research::topic::outline::Pair;
    use research::topic::plan::HoldBack;
    use research::topic::plan::Skip;
    use research::topic::plan::SkipReason;
    use research::topic::plan::Warning;
    use research::topic::question::PlainQuestionRule;
    use research::topic::recognition::UnrecognisedReason;
    use research::topic::round_documents::DocumentRemedy;
    use research::topic::round_documents::UnreadDocument;
    use research::topic::tree::Trim;

    use super::hold_back_recoveries;
    use super::misnamed_extensions;
    use super::outline_not_read;
    use super::rejection;
    use super::skip_reason;
    use super::trim;
    use super::unread_brief;
    use super::unread_fix;
    use super::unread_message;
    use super::warning;
    use super::RE_RUN_CONDUCT;

    #[test]
    fn every_warning_reads_with_what_it_concerns() {
        let rows = [
            (
                Warning::UnseparatedProfiles { line: 2 },
                "outline line 2 names 'profiles:' without a '—', '–', or \
                 '--' separator before it, so it is researched on the web",
            ),
            (
                Warning::UnmatchedFinding {
                    name: "01-x.md".into(),
                    question: "Why?".into(),
                },
                "finding 01-x.md answers 'Why?', which no outline item asks",
            ),
            (
                Warning::IndexesExhausted {
                    question: "M?".into(),
                },
                "no finding index is left to allocate to 'M?', so it is not \
                 planned",
            ),
        ];
        for (given, text) in rows {
            assert_eq!(warning(&given), text);
        }
    }

    #[test]
    fn a_trim_names_its_note_and_how_much_it_dropped() {
        let given = Trim {
            at: NoteRef {
                stem: Stem::parse("01-a-web").expect("a stem"),
                lineage: Lineage::root(),
            },
            recorded: 5,
            cap: 4,
        };
        assert_eq!(
            trim(&given),
            "level note 01-a-web.levels/1 records 5 follow-ups, over its cap \
             of 4; trimmed 1"
        );
    }

    #[test]
    fn a_skip_explains_why_its_profile_cannot_be_researched() {
        let skip = |profile: &str, reason| Skip {
            pair: Pair {
                question: "A?".into(),
                profile: profile.into(),
            },
            reason,
        };
        assert_eq!(
            skip_reason(&skip("arxiv", SkipReason::NotInBrief)),
            "'arxiv' is not in the brief's source_profiles"
        );
        assert_eq!(
            skip_reason(&skip("crossref", SkipReason::NotInstalled)),
            "no 'crossref-profile' skill is installed"
        );
    }

    #[test]
    fn every_note_rejection_reads_as_its_reason() {
        let position = NonZeroUsize::new(2).unwrap_or(NonZeroUsize::MIN);
        let rows = [
            (
                NoteRejection::FailsValidation {
                    code: "E_X",
                    field: None,
                },
                "fails validation: E_X",
            ),
            (
                NoteRejection::FailsValidation {
                    code: "E_X",
                    field: Some("status"),
                },
                "fails validation: E_X on status",
            ),
            (NoteRejection::WrongKind, "kind is not level-note"),
            (
                NoteRejection::LevelDisagreesWithLineage,
                "level does not match its lineage",
            ),
            (NoteRejection::MissingQuestion, "question is missing"),
            (
                NoteRejection::MalformedFollowUps,
                "follow_ups is not a list of questions",
            ),
            (
                NoteRejection::NotAPlainQuestion {
                    follow_up: position,
                    rule: PlainQuestionRule::TooLong,
                },
                "follow-up 2 is longer than 300 characters",
            ),
            (
                NoteRejection::NotAPlainQuestion {
                    follow_up: position,
                    rule: PlainQuestionRule::HiddenCharacter,
                },
                "follow-up 2 contains a hidden or control character",
            ),
            (
                NoteRejection::NotAPlainQuestion {
                    follow_up: position,
                    rule: PlainQuestionRule::Link,
                },
                "follow-up 2 contains a link or host name",
            ),
            (
                NoteRejection::QuestionDisagreesWithCandidate,
                "answers a different question from its node",
            ),
        ];
        for (given, text) in rows {
            assert_eq!(rejection(&given), text);
        }
    }

    fn skip(profile: &str, reason: SkipReason) -> Skip {
        Skip {
            pair: Pair {
                question: "A?".to_owned(),
                profile: profile.to_owned(),
            },
            reason,
        }
    }

    #[test]
    fn each_skip_reason_names_its_own_recovery_once() {
        let hold_back = HoldBack::Skipped(vec![
            skip("crossref", SkipReason::NotInstalled),
            skip("pubmed", SkipReason::NotInBrief),
            skip("crossref", SkipReason::NotInstalled),
        ]);

        assert_eq!(
            hold_back_recoveries(&hold_back),
            [
                "Install the 'crossref-profile' skill, or name an installed \
                 profile in the outline.",
                "Add 'pubmed' to the brief's source_profiles, or fix its name \
                 in the outline.",
            ]
        );
    }

    fn unread(
        document: RoundDocument,
        path: &str,
        reason: UnrecognisedReason,
        exact_name_taken: bool,
    ) -> UnreadDocument {
        UnreadDocument {
            document,
            path: path.to_owned(),
            remedy: DocumentRemedy::of(document, &reason, exact_name_taken),
            reason,
        }
    }

    #[test]
    fn each_document_and_reason_is_worded_with_its_fix() {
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
                let given =
                    unread(document, "X.md", reason.clone(), exact_name_taken);

                assert_eq!(
                    unread_message(&given, "X.md"),
                    format!("X.md was not read: {cause}"),
                    "{document:?} {reason:?}"
                );
                assert_eq!(unread_fix(&given), fix, "{document:?} {reason:?}");
            }
        }
    }

    #[test]
    fn an_unread_outline_stops_conduct_naming_its_absolute_path_and_fix() {
        let given = unread(
            RoundDocument::Outline,
            "outline.md",
            UnrecognisedReason::NoKind,
            false,
        );

        assert_eq!(
            outline_not_read(&given, Path::new("/p/s")),
            "E_TOPIC_RESEARCH_OUTLINE_NOT_READ: /p/s/outline.md was not read: \
             it names no kind; add 'kind: outline' to its frontmatter, then \
             re-run conduct"
        );
    }

    #[test]
    fn an_unread_brief_warns_of_its_consequence_and_fix() {
        let given = unread(
            RoundDocument::Brief,
            "Brief.md",
            UnrecognisedReason::Misnamed {
                kind: TopicMemberKind::Brief,
            },
            false,
        );

        assert_eq!(
            unread_brief(&given),
            "Brief.md was not read: it is not named exactly brief.md, so only \
             web is researched, and ask and report will refuse until it is \
             fixed; rename it to brief.md"
        );
    }

    fn misnamed(
        directory: &str,
        name: &str,
        siblings: &[&str],
    ) -> MisnamedExtension {
        let siblings: Vec<String> =
            siblings.iter().map(|&sibling| sibling.to_owned()).collect();
        MisnamedExtension::of(directory, name, &siblings).expect("misnamed")
    }

    #[test]
    fn the_misnamed_extension_line_is_worded_in_both_remedies() {
        let renamed = misnamed("findings", "07-a-web.MD", &["07-a-web.MD"]);
        let merged = misnamed("reports", "cost.MD", &["cost.MD", "cost.md"]);

        assert_eq!(
            misnamed_extensions(
                std::slice::from_ref(&renamed),
                Path::new("/p/s"),
                RE_RUN_CONDUCT
            ),
            "E_TOPIC_RESEARCH_MISNAMED_EXTENSION: /p/s/findings/07-a-web.MD \
             has an extension that is not lower-case .md and was not read; \
             rename it to 07-a-web.md, then re-run conduct"
        );
        assert_eq!(
            misnamed_extensions(
                std::slice::from_ref(&merged),
                Path::new("/p/s"),
                RE_RUN_CONDUCT
            ),
            "E_TOPIC_RESEARCH_MISNAMED_EXTENSION: /p/s/reports/cost.MD has an \
             extension that is not lower-case .md and was not read; remove it \
             or merge it into cost.md, then re-run conduct"
        );
        assert_eq!(
            misnamed_extensions(
                &[renamed, merged],
                Path::new("/p/s"),
                RE_RUN_CONDUCT
            ),
            "E_TOPIC_RESEARCH_MISNAMED_EXTENSION: entries whose extension is \
             not lower-case .md were not read: /p/s/findings/07-a-web.MD, \
             rename it to 07-a-web.md; /p/s/reports/cost.MD, remove it or \
             merge it into cost.md; then re-run conduct"
        );
    }
}
