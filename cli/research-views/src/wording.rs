//! The approved export's wording for every mark, state and note the topic
//! page shows, each a function of the domain value it words.

use corpus::set::page::Span;
use corpus::set::page::Text;
use research::sources::record::Tier;
use research::topic::coverage::Coverage;
use research::topic::layout::entry::NameRemedy;
use research::topic::layout::kind::RoundDocument;
use research::topic::layout::kind::TopicMemberKind;
use research::topic::layout::BRIEF;
use research::topic::layout::MANIFEST;
use research::topic::layout::OUTLINE;
use research::topic::layout::SYNTHESIS;
use research::topic::lifecycle::ManifestFault;
use research::topic::lifecycle::SetStatus;
use research::topic::outline::DEFAULT_PROFILE;
use research::topic::pair_state::PairState;
use research::topic::reading::summary::OutlineSummary;
use research::topic::recognition::UnrecognisedReason;
use research::topic::round_documents::UnreadDocument;
use research::topic::staleness::StaleCause;

pub const REOPENED: &str = "reopened";
pub const STALE: &str = "stale";
pub const REPORT_REOPENED: &str =
    "may be out of date: the set has been reopened";
pub const UNASSIGNED: &str = "unassigned profile";
pub const FOLLOW_UPS: &str = "follow-ups";
pub const NO_FOLLOW_UPS: &str = "no follow-ups";
pub const UNMATCHED_GROUP: &str = "Unmatched findings";
pub const UNMATCHED_NOTE: &str = "question not in the outline";
pub const UNRECOGNISED_GROUP: &str = "Unrecognised documents";
pub const UNRECOGNISED_MARK: &str = "unrecognised";
pub const SET_ERROR_TITLE: &str = "Set manifest unreadable";
pub const FOCUS_NO_FINDINGS: &str = "not yet researched";
pub const SET_SECTION: &str = "Set";
pub const FINDINGS_SECTION: &str = "Findings";
pub const REPORTS_SECTION: &str = "Reports";
pub const MANIFEST_LABEL: &str = "Manifest";
pub const BRIEF_LABEL: &str = "Brief";
pub const OUTLINE_LABEL: &str = "Outline";
pub const SYNTHESIS_LABEL: &str = "Synthesis";
pub const SOURCES_HEADING: &str = "Sources";
pub const SOURCES_EMPTY: &str = "No sources found.";
pub const SOURCE_OPENS_IN_NEW_TAB: &str = "opens in a new tab";
pub const REJECTED_TIER: &str = "unrecognised tier";
pub const RETRACTED: &str = "retracted";
pub const WITHDRAWN: &str = "withdrawn";

const FINDING_NAME: &str = "NN-question-profile.md";
const LEVEL_NOTE_NAME: &str = "<finding>.levels/<lineage>.md";
const REPORT_NAME: &str =
    "a visible name ending in lower-case .md, directly in reports/";

pub struct EmptyWording {
    pub title: String,
    pub body: String,
}

#[must_use]
pub fn set_error_mark() -> String {
    format!("set error in {MANIFEST}")
}

#[must_use]
pub fn set_error_link() -> String {
    format!("Open {MANIFEST}")
}

#[must_use]
pub fn set_error_body(fault: &ManifestFault) -> String {
    let consequence =
        "so this set has no status. Every member is still listed.";
    match fault {
        ManifestFault::Unparseable => format!(
            "{MANIFEST} has frontmatter that could not be parsed, {consequence}"
        ),
        ManifestFault::BadStatus(None) => {
            format!("{MANIFEST} names no status, {consequence}")
        }
        ManifestFault::BadStatus(Some(status)) => format!(
            "{MANIFEST} has status \u{201c}{status}\u{201d}, which is not a \
             set status, {consequence}"
        ),
    }
}

#[must_use]
pub const fn status_label(status: SetStatus) -> &'static str {
    match status {
        SetStatus::Briefed => "Briefed",
        SetStatus::Outlined => "Outlined",
        SetStatus::Researching => "Researching",
        SetStatus::Synthesised => "Synthesised",
        SetStatus::Complete => "Complete",
    }
}

#[must_use]
pub fn header_meta(round_count: u32, finding_count: usize) -> String {
    format!(
        "{round_count} round{} · {finding_count} finding{}",
        plural(round_count as usize),
        plural(finding_count)
    )
}

#[must_use]
pub fn stale_detail(cause: StaleCause) -> String {
    match cause {
        StaleCause::BehindRounds {
            rounds_covered,
            manifest_round_count,
        } => {
            format!("covers {rounds_covered} of {manifest_round_count} rounds")
        }
        StaleCause::WrittenBeforeReopening => {
            "written before reopening".to_owned()
        }
    }
}

#[must_use]
pub fn coverage(coverage: &Coverage) -> String {
    match coverage {
        Coverage::Answered => "answered".to_owned(),
        Coverage::Partial => "partial".to_owned(),
        Coverage::Unrecognised(text) => text.clone(),
    }
}

#[must_use]
pub fn depth(levels: u32) -> String {
    format!("depth {levels}")
}

#[must_use]
pub fn round(number: u32) -> String {
    format!("round {number}")
}

#[must_use]
pub fn level(level: u32) -> String {
    format!("level {level}")
}

#[must_use]
pub fn focus_area_tag(index: usize) -> String {
    format!("Q{}", index + 1)
}

#[must_use]
pub fn focus_area_rounds(rounds: &[u32]) -> Option<String> {
    match rounds {
        [] => None,
        [only] => Some(round(*only)),
        several => Some(format!("rounds {}", joined(several))),
    }
}

#[must_use]
pub fn checklist_heading(number: u32) -> String {
    format!("Round {number}")
}

#[must_use]
pub fn outline_summary(summary: &OutlineSummary) -> String {
    format!(
        "{} round{} · {} outline item{} · {} of {} pairs researched",
        summary.round_count,
        plural(summary.round_count),
        summary.item_count,
        plural(summary.item_count),
        summary.researched_pair_count,
        summary.pair_count
    )
}

#[must_use]
pub fn also_asked(rounds: &[u32]) -> String {
    format!(
        "also asked in round{} {}",
        plural(rounds.len()),
        joined(rounds)
    )
}

#[must_use]
pub const fn pair_state(state: PairState) -> &'static str {
    match state {
        PairState::Researched => "researched",
        PairState::Outstanding => "outstanding",
        PairState::Skipped => "skipped",
    }
}

#[must_use]
pub const fn tier_label(tier: Tier) -> &'static str {
    match tier {
        Tier::One => "tier-1",
        Tier::Two => "tier-2",
        Tier::Three => "tier-3",
    }
}

#[must_use]
pub fn also_tier(tier: Tier) -> String {
    format!("also {}", tier_label(tier))
}

#[must_use]
pub const fn tier_meaning(tier: Tier) -> &'static str {
    match tier {
        Tier::One => "authoritative primary",
        Tier::Two => "reputable secondary",
        Tier::Three => "unvetted",
    }
}

#[must_use]
pub fn unread_lines(count: usize) -> String {
    format!(
        "{count} line{} in this section could not be read",
        plural(count)
    )
}

#[must_use]
pub const fn kind_phrase(kind: TopicMemberKind) -> &'static str {
    match kind {
        TopicMemberKind::Brief => "a brief",
        TopicMemberKind::Outline => "an outline",
        TopicMemberKind::Synthesis => "a synthesis",
        TopicMemberKind::Finding => "a finding",
        TopicMemberKind::LevelNote => "a level note",
        TopicMemberKind::Report => "a report",
    }
}

#[must_use]
pub fn expected_directory(kind: TopicMemberKind) -> String {
    kind.home().map_or_else(
        || "the set's top level".to_owned(),
        |home| format!("{home}/"),
    )
}

#[must_use]
pub const fn expected_name(kind: TopicMemberKind) -> &'static str {
    match kind {
        TopicMemberKind::Brief => BRIEF,
        TopicMemberKind::Outline => OUTLINE,
        TopicMemberKind::Synthesis => SYNTHESIS,
        TopicMemberKind::Finding => FINDING_NAME,
        TopicMemberKind::LevelNote => LEVEL_NOTE_NAME,
        TopicMemberKind::Report => REPORT_NAME,
    }
}

#[must_use]
pub fn reason(reason: &UnrecognisedReason) -> String {
    match reason {
        UnrecognisedReason::Unparseable => {
            "frontmatter could not be parsed".to_owned()
        }
        UnrecognisedReason::NotAMemberKind { kind } => {
            format!("kind \u{201c}{kind}\u{201d} is not a member kind")
        }
        UnrecognisedReason::NoKind => "no kind declared".to_owned(),
        UnrecognisedReason::Misplaced { kind, .. } => format!(
            "{} belongs in {}",
            kind_phrase(*kind),
            expected_directory(*kind)
        ),
        UnrecognisedReason::Misnamed { kind } => format!(
            "name not accepted for {}: expected {}",
            kind_phrase(*kind),
            expected_name(*kind)
        ),
        UnrecognisedReason::Orphaned { finding_path } => {
            format!("no recognised finding at {finding_path}")
        }
    }
}

#[must_use]
pub fn unrecognised(
    reason: &UnrecognisedReason,
    remedy: Option<&NameRemedy>,
) -> String {
    remedy.map_or_else(
        || self::reason(reason),
        |remedy| format!("extension in the wrong case; {}", remedy.fix()),
    )
}

#[must_use]
pub fn document_remedy(unread: &UnreadDocument) -> String {
    format!("{}; {}", unread.cause(), unread.fix())
}

#[must_use]
pub fn brief_unrecognised(path: &str, remedy: &str) -> Text {
    at_path(
        path,
        &format!(
            " is not read ({remedy}), so only {DEFAULT_PROFILE} is \
             researched"
        ),
    )
}

#[must_use]
pub fn outline_unrecognised(path: &str, remedy: &str) -> Text {
    at_path(
        path,
        &format!(
            " is not read ({remedy}), so no finding can be matched to a \
             question"
        ),
    )
}

#[must_use]
pub fn outline_unreadable(path: &str) -> Text {
    at_path(
        path,
        " could not be read, so no finding can be matched to a question",
    )
}

#[must_use]
pub fn empty_outline() -> EmptyWording {
    EmptyWording {
        title: "No outline yet".to_owned(),
        body: format!(
            "Research rounds are planned in {OUTLINE} once the brief is \
             settled."
        ),
    }
}

#[must_use]
pub fn empty_findings() -> EmptyWording {
    EmptyWording {
        title: "No findings yet".to_owned(),
        body: "Findings appear here as each round is researched.".to_owned(),
    }
}

#[must_use]
pub fn empty_synthesis() -> EmptyWording {
    EmptyWording {
        title: "No synthesis yet".to_owned(),
        body: format!("{SYNTHESIS} is written once the findings are in."),
    }
}

#[must_use]
pub fn empty_reports() -> EmptyWording {
    EmptyWording {
        title: "No reports yet".to_owned(),
        body: "Reports answer questions from the corpus once there is one."
            .to_owned(),
    }
}

#[must_use]
pub fn outline_missing() -> EmptyWording {
    EmptyWording {
        title: format!("No {OUTLINE}"),
        body: unseen_in_another_case(
            "Every finding is unmatched",
            RoundDocument::Outline,
        ),
    }
}

#[must_use]
pub fn brief_missing() -> EmptyWording {
    EmptyWording {
        title: format!("No {BRIEF}"),
        body: unseen_in_another_case(
            &format!("Only {DEFAULT_PROFILE} is researched"),
            RoundDocument::Brief,
        ),
    }
}

fn unseen_in_another_case(
    consequence: &str,
    document: RoundDocument,
) -> String {
    let exact_name = document.file_name();
    format!(
        "{consequence}. The {} is read only when named exactly {exact_name}; \
         rename one named in another letter case, such as {}, which this \
         page cannot show.",
        document.kind().name(),
        capitalised(exact_name)
    )
}

fn capitalised(name: &str) -> String {
    let mut letters = name.chars();
    letters.next().map_or_else(String::new, |first| {
        first.to_uppercase().chain(letters).collect()
    })
}

fn at_path(path: &str, rest: &str) -> Text {
    Text(vec![
        Span::Code(path.to_owned()),
        Span::Plain(rest.to_owned()),
    ])
}

const fn plural(count: usize) -> &'static str {
    if count == 1 {
        ""
    } else {
        "s"
    }
}

fn joined(numbers: &[u32]) -> String {
    numbers
        .iter()
        .map(u32::to_string)
        .collect::<Vec<_>>()
        .join(", ")
}
