use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::error::Error;
use std::path::Path;

use corpus::set::page::Span;
use corpus::set::page::Text;
use research::sources::record::Tier;
use research::topic::coverage::Coverage;
use research::topic::layout::entry::NameRemedy;
use research::topic::layout::kind::RoundDocument;
use research::topic::layout::kind::TopicMemberKind;
use research::topic::lifecycle::ManifestFault;
use research::topic::lifecycle::SetStatus;
use research::topic::pair_state::PairState;
use research::topic::reading::summary::OutlineSummary;
use research::topic::recognition::UnrecognisedReason;
use research::topic::round_documents::DocumentRemedy;
use research::topic::round_documents::UnreadDocument;
use research::topic::staleness::StaleCause;
use research_views::wording;

type TestError = Box<dyn Error>;

const LABEL_ROWS: usize = 108;

#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
enum Label {
    Reopened,
    SetErrorMark,
    Stale,
    StaleDetail,
    ReportReopened,
    Coverage,
    Depth,
    Round,
    Unassigned,
    Level,
    FollowUps,
    NoFollowUps,
    UnmatchedGroup,
    UnmatchedNote,
    UnrecognisedGroup,
    UnrecognisedMark,
    KindPhrase,
    ExpectedDirectory,
    ExpectedName,
    Reason,
    DocumentRemedy,
    BriefUnrecognised,
    OutlineUnreadable,
    OutlineUnrecognised,
    EmptyOutline,
    EmptyFindings,
    EmptySynthesis,
    EmptyReports,
    OutlineMissing,
    BriefMissing,
    SetErrorTitle,
    SetErrorBody,
    SetErrorLink,
    FocusNoFindings,
    OutlineSummary,
    AlsoAsked,
    PairState,
    Status,
    HeaderMeta,
    Section,
    SetEntry,
    FocusAreaTag,
    FocusAreaRounds,
    ChecklistHeading,
    SourcesHeading,
    SourcesEmpty,
    SourceOpensInNewTab,
    RejectedTier,
    Retracted,
    Withdrawn,
    Tier,
    AlsoTier,
    TierMeaning,
    UnreadLines,
}

impl Label {
    const ALL: [Self; 54] = [
        Self::Reopened,
        Self::SetErrorMark,
        Self::Stale,
        Self::StaleDetail,
        Self::ReportReopened,
        Self::Coverage,
        Self::Depth,
        Self::Round,
        Self::Unassigned,
        Self::Level,
        Self::FollowUps,
        Self::NoFollowUps,
        Self::UnmatchedGroup,
        Self::UnmatchedNote,
        Self::UnrecognisedGroup,
        Self::UnrecognisedMark,
        Self::KindPhrase,
        Self::ExpectedDirectory,
        Self::ExpectedName,
        Self::Reason,
        Self::DocumentRemedy,
        Self::BriefUnrecognised,
        Self::OutlineUnreadable,
        Self::OutlineUnrecognised,
        Self::EmptyOutline,
        Self::EmptyFindings,
        Self::EmptySynthesis,
        Self::EmptyReports,
        Self::OutlineMissing,
        Self::BriefMissing,
        Self::SetErrorTitle,
        Self::SetErrorBody,
        Self::SetErrorLink,
        Self::FocusNoFindings,
        Self::OutlineSummary,
        Self::AlsoAsked,
        Self::PairState,
        Self::Status,
        Self::HeaderMeta,
        Self::Section,
        Self::SetEntry,
        Self::FocusAreaTag,
        Self::FocusAreaRounds,
        Self::ChecklistHeading,
        Self::SourcesHeading,
        Self::SourcesEmpty,
        Self::SourceOpensInNewTab,
        Self::RejectedTier,
        Self::Retracted,
        Self::Withdrawn,
        Self::Tier,
        Self::AlsoTier,
        Self::TierMeaning,
        Self::UnreadLines,
    ];

    const fn name(self) -> &'static str {
        match self {
            Self::Reopened => "reopened",
            Self::SetErrorMark => "set-error-mark",
            Self::Stale => "stale",
            Self::StaleDetail => "stale-detail",
            Self::ReportReopened => "report-reopened",
            Self::Coverage => "coverage",
            Self::Depth => "depth",
            Self::Round => "round",
            Self::Unassigned => "unassigned",
            Self::Level => "level",
            Self::FollowUps => "follow-ups",
            Self::NoFollowUps => "no-follow-ups",
            Self::UnmatchedGroup => "unmatched-group",
            Self::UnmatchedNote => "unmatched-note",
            Self::UnrecognisedGroup => "unrecognised-group",
            Self::UnrecognisedMark => "unrecognised-mark",
            Self::KindPhrase => "kind-phrase",
            Self::ExpectedDirectory => "expected-directory",
            Self::ExpectedName => "expected-name",
            Self::Reason => "reason",
            Self::DocumentRemedy => "document-remedy",
            Self::BriefUnrecognised => "brief-unrecognised",
            Self::OutlineUnreadable => "outline-unreadable",
            Self::OutlineUnrecognised => "outline-unrecognised",
            Self::EmptyOutline => "empty-outline",
            Self::EmptyFindings => "empty-findings",
            Self::EmptySynthesis => "empty-synthesis",
            Self::EmptyReports => "empty-reports",
            Self::OutlineMissing => "outline-missing",
            Self::BriefMissing => "brief-missing",
            Self::SetErrorTitle => "set-error-title",
            Self::SetErrorBody => "set-error-body",
            Self::SetErrorLink => "set-error-link",
            Self::FocusNoFindings => "focus-no-findings",
            Self::OutlineSummary => "outline-summary",
            Self::AlsoAsked => "also-asked",
            Self::PairState => "pair-state",
            Self::Status => "status",
            Self::HeaderMeta => "header-meta",
            Self::Section => "section",
            Self::SetEntry => "set-entry",
            Self::FocusAreaTag => "focus-area-tag",
            Self::FocusAreaRounds => "focus-area-rounds",
            Self::ChecklistHeading => "checklist-heading",
            Self::SourcesHeading => "sources-heading",
            Self::SourcesEmpty => "sources-empty",
            Self::SourceOpensInNewTab => "source-opens-in-new-tab",
            Self::RejectedTier => "rejected-tier",
            Self::Retracted => "retracted",
            Self::Withdrawn => "withdrawn",
            Self::Tier => "tier",
            Self::AlsoTier => "also-tier",
            Self::TierMeaning => "tier-meaning",
            Self::UnreadLines => "unread-lines",
        }
    }

    fn named(name: &str) -> Option<Self> {
        Self::ALL.into_iter().find(|label| label.name() == name)
    }
}

struct Row {
    label: String,
    inputs: BTreeMap<String, String>,
    text: String,
}

impl Row {
    fn input(&self, key: &str) -> Result<&str, TestError> {
        self.inputs
            .get(key)
            .map(String::as_str)
            .ok_or_else(|| format!("{} needs {key}", self.label).into())
    }

    fn number<T: std::str::FromStr>(&self, key: &str) -> Result<T, TestError>
    where
        T::Err: Error + 'static,
    {
        Ok(self.input(key)?.parse()?)
    }

    fn numbers(&self, key: &str) -> Result<Vec<u32>, TestError> {
        self.input(key)?
            .split(',')
            .map(|number| Ok(number.parse()?))
            .collect()
    }

    fn kind(&self) -> Result<TopicMemberKind, TestError> {
        let name = self.input("kind")?;
        TopicMemberKind::named(name)
            .ok_or_else(|| format!("no kind is named {name}").into())
    }

    fn tier(&self) -> Result<Tier, TestError> {
        let name = format!("tier-{}", self.input("n")?);
        Tier::named(&name).ok_or_else(|| format!("no tier is {name}").into())
    }

    fn document(&self) -> Result<RoundDocument, TestError> {
        let name = self.input("document")?;
        RoundDocument::ALL
            .into_iter()
            .find(|document| document.name() == name)
            .ok_or_else(|| format!("no round document is named {name}").into())
    }

    fn reason(&self) -> Result<UnrecognisedReason, TestError> {
        Ok(match self.input("reason")? {
            "unparseable" => UnrecognisedReason::Unparseable,
            "not-member-kind" => UnrecognisedReason::NotAMemberKind {
                kind: self.input("kind")?.to_owned(),
            },
            "no-kind" => UnrecognisedReason::NoKind,
            "misplaced" => UnrecognisedReason::Misplaced {
                kind: self.kind()?,
                directory: self.inputs.get("directory").cloned(),
            },
            "misnamed" => UnrecognisedReason::Misnamed { kind: self.kind()? },
            "orphaned" => UnrecognisedReason::Orphaned {
                finding_path: self.input("finding")?.to_owned(),
            },
            other => return Err(format!("no reason is named {other}").into()),
        })
    }

    fn remedy(&self) -> Result<DocumentRemedy, TestError> {
        let exact_name = self.document()?.file_name().to_owned();
        Ok(match self.input("remedy")? {
            "fix-frontmatter" => DocumentRemedy::FixFrontmatter,
            "add-kind" => DocumentRemedy::AddKind,
            "set-kind" => DocumentRemedy::SetKind,
            "rename-to" => {
                DocumentRemedy::Name(NameRemedy::RenameTo(exact_name))
            }
            "remove-or-merge-into" => {
                DocumentRemedy::Name(NameRemedy::RemoveOrMergeInto(exact_name))
            }
            other => return Err(format!("no remedy is named {other}").into()),
        })
    }
}

fn rows() -> Result<Vec<Row>, TestError> {
    let path =
        Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/fixtures/labels.tsv");
    let text = std::fs::read_to_string(path)?;
    let mut lines = text.lines().filter(|line| !line.starts_with('#'));
    assert_eq!(lines.next(), Some("label\tinputs\ttext"));
    lines
        .map(|line| {
            let mut columns = line.split('\t');
            let (Some(label), Some(inputs), Some(text), None) = (
                columns.next(),
                columns.next(),
                columns.next(),
                columns.next(),
            ) else {
                return Err(format!("{line:?} has not three columns").into());
            };
            let inputs = inputs
                .split('|')
                .filter(|pair| !pair.is_empty())
                .map(|pair| {
                    let (key, value) = pair
                        .split_once('=')
                        .ok_or_else(|| format!("{pair:?} is no input"))?;
                    Ok((key.to_owned(), value.to_owned()))
                })
                .collect::<Result<_, TestError>>()?;
            Ok(Row {
                label: label.to_owned(),
                inputs,
                text: text.to_owned(),
            })
        })
        .collect()
}

fn rendered(text: &Text) -> String {
    text.0
        .iter()
        .map(|span| match span {
            Span::Plain(text) | Span::Code(text) => text.as_str(),
            Span::Link(link) => link.text.as_str(),
        })
        .collect()
}

fn empty(wording: &wording::EmptyWording) -> String {
    format!("{} \u{2014} {}", wording.title, wording.body)
}

#[allow(clippy::too_many_lines)]
fn worded(label: Label, row: &Row) -> Result<String, TestError> {
    Ok(match label {
        Label::Reopened => wording::REOPENED.to_owned(),
        Label::SetErrorMark => wording::set_error_mark(),
        Label::Stale => wording::STALE.to_owned(),
        Label::StaleDetail => {
            wording::stale_detail(match row.input("cause")? {
                "behind-rounds" => StaleCause::BehindRounds {
                    rounds_covered: row.number("covered")?,
                    manifest_round_count: row.number("of")?,
                },
                _ => StaleCause::WrittenBeforeReopening,
            })
        }
        Label::ReportReopened => wording::REPORT_REOPENED.to_owned(),
        Label::Coverage => wording::coverage(&match row.input("coverage")? {
            "answered" => Coverage::Answered,
            "partial" => Coverage::Partial,
            other => Coverage::Unrecognised(other.to_owned()),
        }),
        Label::Depth => wording::depth(row.number("n")?),
        Label::Round => wording::round(row.number("n")?),
        Label::Unassigned => wording::UNASSIGNED.to_owned(),
        Label::Level => wording::level(row.number("n")?),
        Label::FollowUps => wording::FOLLOW_UPS.to_owned(),
        Label::NoFollowUps => wording::NO_FOLLOW_UPS.to_owned(),
        Label::UnmatchedGroup => wording::UNMATCHED_GROUP.to_owned(),
        Label::UnmatchedNote => wording::UNMATCHED_NOTE.to_owned(),
        Label::UnrecognisedGroup => wording::UNRECOGNISED_GROUP.to_owned(),
        Label::UnrecognisedMark => wording::UNRECOGNISED_MARK.to_owned(),
        Label::KindPhrase => wording::kind_phrase(row.kind()?).to_owned(),
        Label::ExpectedDirectory => wording::expected_directory(row.kind()?),
        Label::ExpectedName => wording::expected_name(row.kind()?).to_owned(),
        Label::Reason => wording::reason(&row.reason()?),
        Label::DocumentRemedy => wording::document_remedy(&UnreadDocument {
            document: row.document()?,
            path: "X.md".to_owned(),
            reason: row.reason()?,
            remedy: row.remedy()?,
        }),
        Label::BriefUnrecognised => rendered(&wording::brief_unrecognised(
            row.input("path")?,
            row.input("remedy")?,
        )),
        Label::OutlineUnreadable => {
            rendered(&wording::outline_unreadable(row.input("path")?))
        }
        Label::OutlineUnrecognised => rendered(&wording::outline_unrecognised(
            row.input("path")?,
            row.input("remedy")?,
        )),
        Label::EmptyOutline => empty(&wording::empty_outline()),
        Label::EmptyFindings => empty(&wording::empty_findings()),
        Label::EmptySynthesis => empty(&wording::empty_synthesis()),
        Label::EmptyReports => empty(&wording::empty_reports()),
        Label::OutlineMissing => empty(&wording::outline_missing()),
        Label::BriefMissing => empty(&wording::brief_missing()),
        Label::SetErrorTitle => wording::SET_ERROR_TITLE.to_owned(),
        Label::SetErrorBody => wording::set_error_body(&match row
            .input("fault")?
        {
            "unparseable" => ManifestFault::Unparseable,
            _ => ManifestFault::BadStatus(row.inputs.get("status").cloned()),
        }),
        Label::SetErrorLink => wording::set_error_link(),
        Label::FocusNoFindings => wording::FOCUS_NO_FINDINGS.to_owned(),
        Label::OutlineSummary => wording::outline_summary(&OutlineSummary {
            round_count: row.number("rounds")?,
            item_count: row.number("items")?,
            pair_count: row.number("pairs")?,
            researched_pair_count: row.number("researched")?,
        }),
        Label::AlsoAsked => wording::also_asked(&row.numbers("rounds")?),
        Label::PairState => wording::pair_state(match row.input("state")? {
            "researched" => PairState::Researched,
            "outstanding" => PairState::Outstanding,
            _ => PairState::Skipped,
        })
        .to_owned(),
        Label::Status => {
            let name = row.input("status")?;
            let status = SetStatus::named(name)
                .ok_or_else(|| format!("no status is named {name}"))?;
            wording::status_label(status).to_owned()
        }
        Label::HeaderMeta => {
            wording::header_meta(row.number("rounds")?, row.number("findings")?)
        }
        Label::Section => match row.input("section")? {
            "set" => wording::SET_SECTION,
            "findings" => wording::FINDINGS_SECTION,
            _ => wording::REPORTS_SECTION,
        }
        .to_owned(),
        Label::SetEntry => match row.input("document")? {
            "manifest" => wording::MANIFEST_LABEL,
            "brief" => wording::BRIEF_LABEL,
            "outline" => wording::OUTLINE_LABEL,
            _ => wording::SYNTHESIS_LABEL,
        }
        .to_owned(),
        Label::FocusAreaTag => wording::focus_area_tag(row.number("index")?),
        Label::FocusAreaRounds => {
            wording::focus_area_rounds(&row.numbers("rounds")?)
                .unwrap_or_default()
        }
        Label::ChecklistHeading => wording::checklist_heading(row.number("n")?),
        Label::SourcesHeading => wording::SOURCES_HEADING.to_owned(),
        Label::SourcesEmpty => wording::SOURCES_EMPTY.to_owned(),
        Label::SourceOpensInNewTab => {
            wording::SOURCE_OPENS_IN_NEW_TAB.to_owned()
        }
        Label::RejectedTier => wording::REJECTED_TIER.to_owned(),
        Label::Retracted => wording::RETRACTED.to_owned(),
        Label::Withdrawn => wording::WITHDRAWN.to_owned(),
        Label::Tier => wording::tier_label(row.tier()?).to_owned(),
        Label::AlsoTier => wording::also_tier(row.tier()?),
        Label::TierMeaning => wording::tier_meaning(row.tier()?).to_owned(),
        Label::UnreadLines => wording::unread_lines(row.number("n")?),
    })
}

#[test]
fn every_label_reads_as_the_export_words_it() -> Result<(), TestError> {
    let rows = rows()?;
    assert_eq!(
        rows.len(),
        LABEL_ROWS,
        "the label table lost or gained rows"
    );

    for row in &rows {
        let label = Label::named(&row.label)
            .ok_or_else(|| format!("no label is named {}", row.label))?;
        assert_eq!(
            worded(label, row)?,
            row.text,
            "{} {:?}",
            row.label,
            row.inputs
        );
    }

    let tabled: BTreeSet<&str> =
        rows.iter().map(|row| row.label.as_str()).collect();
    let known: BTreeSet<&str> =
        Label::ALL.into_iter().map(Label::name).collect();
    assert_eq!(tabled, known, "every label the page words has a row");
    Ok(())
}

#[test]
fn a_focus_area_asked_in_no_round_has_no_rounds_wording() {
    assert_eq!(wording::focus_area_rounds(&[]), None);
}
