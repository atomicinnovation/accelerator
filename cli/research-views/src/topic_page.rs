//! A topic-research set's topic reading laid out as its topic page, as the
//! approved export lays the set page out.

use corpus::set::page::Block;
use corpus::set::page::Checklist;
use corpus::set::page::ChecklistGroup;
use corpus::set::page::ChecklistItem;
use corpus::set::page::Details;
use corpus::set::page::EmptyState;
use corpus::set::page::Entry;
use corpus::set::page::Group;
use corpus::set::page::Link;
use corpus::set::page::Mark;
use corpus::set::page::MemberBody;
use corpus::set::page::MemberPresentation;
use corpus::set::page::Notice;
use corpus::set::page::NoticeTone;
use corpus::set::page::PageHeader;
use corpus::set::page::Pip;
use corpus::set::page::RejectedTier;
use corpus::set::page::Replacement;
use corpus::set::page::Reveal;
use corpus::set::page::Section;
use corpus::set::page::SectionContent;
use corpus::set::page::SetPageDocument;
use corpus::set::page::SourceEntry;
use corpus::set::page::SourceMetadataPair;
use corpus::set::page::SourceTier;
use corpus::set::page::Sources;
use corpus::set::page::Stage;
use corpus::set::page::Text;
use corpus::set::page::TieredSource;
use corpus::set::page::Token;
use corpus::set::page::TokenStyle;
use corpus::set::page::Tone;
use corpus::set::page::UnreadLines;
use corpus::set::page::WebAddress;
use research::sources::record::Tier;
use research::topic::coverage::Coverage;
use research::topic::layout::kind::TopicMemberKind;
use research::topic::layout::kind::MANIFEST_KIND;
use research::topic::lifecycle::Manifest;
use research::topic::lifecycle::ManifestStanding;
use research::topic::lifecycle::SetStatus;
use research::topic::pair_state::PairState;
use research::topic::reading::outline_presence::OutlinePresence;
use research::topic::reading::FindingReading;
use research::topic::reading::ItemReading;
use research::topic::reading::LevelNoteReading;
use research::topic::reading::MemberReading;
use research::topic::reading::MemberRole;
use research::topic::reading::MemberStatus;
use research::topic::reading::PairReading;
use research::topic::reading::ReportReading;
use research::topic::reading::TopicReading;
use research::topic::round_documents::BriefStanding;
use research::topic::round_documents::OutlineStanding;
use research::topic::sources_section::tier_text::TierText;
use research::topic::sources_section::CitedSource;
use research::topic::sources_section::SourcesSection;
use research::topic::sources_section::TierReading;
use research::topic::staleness::Staleness;

use crate::member_sources::MemberSources;
use crate::wording;
use crate::wording::EmptyWording;

#[must_use]
pub fn topic_page(
    reading: &TopicReading,
    sources: &MemberSources<'_>,
) -> SetPageDocument {
    let page = Page { reading, sources };
    SetPageDocument {
        header: page.header(),
        banner: page.banner(),
        default_member: reading.opening_member.clone(),
        sections: page.sections(),
        members: reading
            .members
            .iter()
            .map(|member| page.member(member))
            .collect(),
    }
}

struct Page<'r> {
    reading: &'r TopicReading,
    sources: &'r MemberSources<'r>,
}

impl Page<'_> {
    const fn trusted(&self) -> Option<&Manifest> {
        match &self.reading.manifest.standing {
            ManifestStanding::Trusted(manifest) => Some(manifest),
            ManifestStanding::Untrusted(_) => None,
        }
    }

    fn reopened(&self) -> bool {
        self.trusted().is_some_and(|manifest| manifest.reopened)
    }

    fn header(&self) -> PageHeader {
        let Some(manifest) = self.trusted() else {
            return PageHeader {
                title: self.reading.title.clone(),
                marks: vec![Mark::new(Tone::Red, &wording::set_error_mark())],
                meta: None,
            };
        };
        let reopened = manifest
            .reopened
            .then(|| Mark::new(Tone::Strong, wording::REOPENED));
        PageHeader {
            title: self.reading.title.clone(),
            marks: [Some(status_mark(manifest.status)), reopened]
                .into_iter()
                .flatten()
                .collect(),
            meta: Some(Text::plain(&wording::header_meta(
                manifest.round_count,
                self.reading.finding_count,
            ))),
        }
    }

    fn banner(&self) -> Option<Notice> {
        let ManifestStanding::Untrusted(fault) =
            &self.reading.manifest.standing
        else {
            return None;
        };
        Some(Notice {
            tone: NoticeTone::Error,
            title: Some(wording::SET_ERROR_TITLE.to_owned()),
            body: Text::plain(&wording::set_error_body(fault)),
            link: Some(Link {
                href: self.reading.manifest.path.clone(),
                text: wording::set_error_link(),
            }),
        })
    }

    fn sections(&self) -> Vec<Section> {
        [
            Some(self.set_section()),
            Some(self.findings_section()),
            self.unmatched_section(),
            Some(self.reports_section()),
            self.unrecognised_section(),
        ]
        .into_iter()
        .flatten()
        .collect()
    }

    fn set_section(&self) -> Section {
        let manifest = &self.reading.manifest.path;
        let entries = [
            vec![labelled_link(wording::MANIFEST_LABEL, manifest)],
            self.brief_place(),
            self.outline_place(),
            vec![self.synthesis_place()],
        ]
        .concat();
        entries_section(wording::SET_SECTION, None, None, entries)
    }

    fn brief_place(&self) -> Vec<Entry> {
        vec![match &self.reading.brief {
            Some(BriefStanding::Recognised { path }) => {
                labelled_link(wording::BRIEF_LABEL, path)
            }
            Some(BriefStanding::Unrecognised(unread)) => {
                Entry::note(vec![wording::brief_unrecognised(
                    &unread.path,
                    &wording::document_remedy(unread),
                )])
            }
            None => empty_note(&wording::brief_missing()),
        }]
    }

    fn outline_place(&self) -> Vec<Entry> {
        match self.reading.outline_presence {
            OutlinePresence::Present => self.present_outline(),
            OutlinePresence::NotYetOutlined => {
                vec![empty_note(&wording::empty_outline())]
            }
            OutlinePresence::MissingBesideFindings => {
                vec![empty_note(&wording::outline_missing())]
            }
        }
    }

    fn present_outline(&self) -> Vec<Entry> {
        match &self.reading.outline {
            Some(OutlineStanding::Recognised { path, readable }) => {
                let link = labelled_link(wording::OUTLINE_LABEL, path);
                if *readable {
                    vec![link]
                } else {
                    vec![
                        link,
                        Entry::note(vec![wording::outline_unreadable(path)]),
                    ]
                }
            }
            Some(OutlineStanding::Unrecognised(unread)) => {
                vec![Entry::note(vec![wording::outline_unrecognised(
                    &unread.path,
                    &wording::document_remedy(unread),
                )])]
            }
            None => Vec::new(),
        }
    }

    fn synthesis_place(&self) -> Entry {
        self.reading.synthesis.as_ref().map_or_else(
            || empty_note(&wording::empty_synthesis()),
            |synthesis| Entry {
                marks: stale_mark(synthesis.staleness.as_ref())
                    .into_iter()
                    .collect(),
                ..labelled_link(wording::SYNTHESIS_LABEL, &synthesis.path)
            },
        )
    }

    fn findings_section(&self) -> Section {
        let count = self.reading.finding_count;
        let groups = if count == 0 {
            Vec::new()
        } else {
            self.reading
                .focus_areas
                .iter()
                .enumerate()
                .map(|(at, area)| Group {
                    tag: Some(wording::focus_area_tag(at)),
                    heading: area.question.clone(),
                    subheading: wording::focus_area_rounds(&area.rounds),
                    empty: area
                        .findings
                        .is_empty()
                        .then(|| Text::plain(wording::FOCUS_NO_FINDINGS)),
                    entries: area
                        .findings
                        .iter()
                        .map(|placed| {
                            let mut entry = Self::finding(&placed.finding);
                            if placed.unassigned_profile {
                                entry.marks.push(Mark::new(
                                    Tone::Quiet,
                                    wording::UNASSIGNED,
                                ));
                            }
                            entry
                        })
                        .collect(),
                })
                .collect()
        };
        Section {
            title: wording::FINDINGS_SECTION.to_owned(),
            count: counted(count),
            note: None,
            empty: (count == 0)
                .then(|| empty_state(&wording::empty_findings())),
            content: SectionContent::Groups(groups),
        }
    }

    fn unmatched_section(&self) -> Option<Section> {
        let unmatched = &self.reading.unmatched_findings;
        (!unmatched.is_empty()).then(|| {
            entries_section(
                wording::UNMATCHED_GROUP,
                counted(unmatched.len()),
                Some(Text::plain(wording::UNMATCHED_NOTE)),
                unmatched
                    .iter()
                    .map(|unmatched| Entry {
                        label: unmatched.question.as_deref().map(Text::plain),
                        ..Self::finding(&unmatched.finding)
                    })
                    .collect(),
            )
        })
    }

    fn reports_section(&self) -> Section {
        let reports = &self.reading.reports;
        Section {
            empty: reports
                .is_empty()
                .then(|| empty_state(&wording::empty_reports())),
            ..entries_section(
                wording::REPORTS_SECTION,
                counted(reports.len()),
                None,
                reports.iter().map(|report| self.report(report)).collect(),
            )
        }
    }

    fn unrecognised_section(&self) -> Option<Section> {
        let unrecognised = &self.reading.unrecognised_members;
        (!unrecognised.is_empty()).then(|| {
            entries_section(
                wording::UNRECOGNISED_GROUP,
                counted(unrecognised.len()),
                None,
                unrecognised
                    .iter()
                    .map(|member| Entry {
                        path: Some(member.path.clone()),
                        notes: vec![Text::plain(&wording::unrecognised(
                            &member.reason,
                            member.remedy.as_ref(),
                        ))],
                        ..Entry::link(&member.path)
                    })
                    .collect(),
            )
        })
    }

    fn finding(finding: &FindingReading) -> Entry {
        let tokens = [
            finding
                .profile
                .as_deref()
                .map(|profile| token(TokenStyle::Emphasis, profile)),
            Some(token(
                TokenStyle::Muted,
                &wording::depth(finding.depth.levels()),
            )),
            finding
                .round
                .map(|round| token(TokenStyle::Muted, &wording::round(round))),
        ];
        Entry {
            tokens: tokens.into_iter().flatten().collect(),
            reveal: Reveal::WhileOpen,
            children: finding
                .level_notes
                .iter()
                .map(Self::level_note)
                .collect(),
            ..Entry::link(&finding.path)
        }
    }

    fn level_note(note: &LevelNoteReading) -> Entry {
        let label = note
            .question
            .clone()
            .unwrap_or_else(|| titled(note.title.as_deref(), &note.path));
        let follow_ups = (!note.follow_ups.is_empty()).then(|| Details {
            heading: wording::FOLLOW_UPS.to_owned(),
            items: note
                .follow_ups
                .iter()
                .map(|follow_up| Text::plain(follow_up))
                .collect(),
        });
        Entry {
            label: Some(Text::plain(&label)),
            tag: Some(note.lineage.to_string()),
            tokens: vec![token(
                TokenStyle::Muted,
                &wording::level(note.level.get()),
            )],
            notes: if follow_ups.is_some() {
                Vec::new()
            } else {
                vec![Text::plain(wording::NO_FOLLOW_UPS)]
            },
            details: follow_ups,
            ..Entry::link(&note.path)
        }
    }

    fn report(&self, report: &ReportReading) -> Entry {
        let label = report
            .question
            .clone()
            .unwrap_or_else(|| titled(report.title.as_deref(), &report.path));
        Entry {
            label: Some(Text::plain(&label)),
            marks: Self::report_marks(report),
            notes: self.report_notes(),
            ..Entry::link(&report.path)
        }
    }

    fn report_marks(report: &ReportReading) -> Vec<Mark> {
        [
            report.coverage.as_ref().map(coverage_mark),
            stale_mark(report.staleness.as_ref()),
        ]
        .into_iter()
        .flatten()
        .collect()
    }

    fn report_notes(&self) -> Vec<Text> {
        if self.reopened() {
            vec![Text::plain(wording::REPORT_REOPENED)]
        } else {
            Vec::new()
        }
    }

    fn member(&self, member: &MemberReading) -> MemberPresentation {
        let is_report =
            member.role == MemberRole::Recognised(TopicMemberKind::Report);
        MemberPresentation {
            path: member.path.clone(),
            title: Some(titled(member.title.as_deref(), &member.path)),
            marks: Self::member_marks(member),
            notes: if is_report {
                self.report_notes()
            } else {
                Vec::new()
            },
            body: self.body_of(&member.path),
        }
    }

    fn member_marks(member: &MemberReading) -> Vec<Mark> {
        let role = match &member.role {
            MemberRole::Manifest => Mark::new(Tone::Neutral, MANIFEST_KIND),
            MemberRole::Recognised(kind) => {
                Mark::new(Tone::Neutral, kind.name())
            }
            MemberRole::Unrecognised { reason, remedy } => Mark {
                detail: Some(wording::unrecognised(reason, remedy.as_ref())),
                ..Mark::new(Tone::Red, wording::UNRECOGNISED_MARK)
            },
        };
        [
            Some(role),
            member.status.as_ref().map(member_status_mark),
            member.coverage.as_ref().map(coverage_mark),
            stale_mark(member.staleness.as_ref()),
            member
                .day
                .as_deref()
                .map(|day| Mark::new(Tone::Neutral, day)),
        ]
        .into_iter()
        .flatten()
        .collect()
    }

    fn body_of(&self, path: &str) -> MemberBody {
        if self.unreadable_outline() == Some(path) {
            return MemberBody {
                replacements: Vec::new(),
                unreadable: Some(Notice {
                    tone: NoticeTone::Neutral,
                    title: None,
                    body: wording::outline_unreadable(path),
                    link: None,
                }),
            };
        }
        MemberBody {
            replacements: without_overlaps(
                [self.checklist_of(path), self.sources_replacement(path)]
                    .into_iter()
                    .flatten(),
            ),
            unreadable: None,
        }
    }

    fn outline_path(&self) -> Option<&str> {
        match &self.reading.outline {
            Some(OutlineStanding::Recognised { path, .. }) => Some(path),
            Some(OutlineStanding::Unrecognised(_)) | None => None,
        }
    }

    fn unreadable_outline(&self) -> Option<&str> {
        match &self.reading.outline {
            Some(OutlineStanding::Recognised {
                path,
                readable: false,
            }) => Some(path),
            Some(_) | None => None,
        }
    }

    fn checklist_of(&self, path: &str) -> Option<Replacement> {
        if self.outline_path() == Some(path) {
            self.checklist()
        } else {
            None
        }
    }

    fn sources_replacement(&self, path: &str) -> Option<Replacement> {
        let section = self.sources.section(path)?;
        let span = section.span()?;
        Some(Replacement {
            first_line: span.start(),
            last_line: span.end() - 1,
            block: Block::Sources(sources_block(section)),
        })
    }

    fn checklist(&self) -> Option<Replacement> {
        let lines = self.reading.round_lines.as_ref()?;
        Some(Replacement {
            first_line: *lines.start(),
            last_line: *lines.end(),
            block: Block::Checklist(Checklist {
                summary: Some(Text::plain(&wording::outline_summary(
                    &self.reading.summary,
                ))),
                groups: self
                    .reading
                    .rounds
                    .iter()
                    .map(|round| ChecklistGroup {
                        heading: round.number.map(wording::checklist_heading),
                        items: round.items.iter().map(checklist_item).collect(),
                    })
                    .collect(),
            }),
        })
    }
}

/// Keeps each candidate that shares no line with one kept before it, so the
/// earlier a candidate comes the higher its priority, and orders the kept by
/// their first line.
fn without_overlaps(
    candidates: impl IntoIterator<Item = Replacement>,
) -> Vec<Replacement> {
    let mut kept: Vec<Replacement> = Vec::new();
    for candidate in candidates {
        if !kept.iter().any(|placed| overlap(placed, &candidate)) {
            kept.push(candidate);
        }
    }
    kept.sort_by_key(|replacement| replacement.first_line);
    kept
}

const fn overlap(one: &Replacement, other: &Replacement) -> bool {
    one.first_line <= other.last_line && other.first_line <= one.last_line
}

fn sources_block(section: &SourcesSection<'_>) -> Sources {
    let entries = section.entries();
    let unread = section.unread();
    let declared_empty =
        matches!(section, SourcesSection::DeclaredEmpty { .. });
    let shows_empty =
        entries.is_empty() && (declared_empty || unread.is_empty());
    Sources {
        heading: wording::SOURCES_HEADING.to_owned(),
        entries: entries.iter().map(source_entry).collect(),
        empty_state: shows_empty.then(|| wording::SOURCES_EMPTY.to_owned()),
        unread: (!unread.is_empty()).then(|| UnreadLines {
            summary: wording::unread_lines(unread.len()),
            lines: unread.iter().map(|line| line.text.clone()).collect(),
        }),
        link_opens_in_new_tab: wording::SOURCE_OPENS_IN_NEW_TAB.to_owned(),
    }
}

fn source_entry(source: &CitedSource) -> SourceEntry {
    SourceEntry {
        title: source.title.clone(),
        url: WebAddress::parse(&source.url),
        tier: match &source.tier {
            TierReading::Parsed(tier) => {
                SourceTier::Tiered(Box::new(tiered_source(tier)))
            }
            TierReading::Rejected(text) => SourceTier::Rejected(RejectedTier {
                label: wording::REJECTED_TIER.to_owned(),
                text: text.clone(),
            }),
        },
        venue: source.venue.clone(),
        metadata: source
            .metadata
            .iter()
            .map(|pair| SourceMetadataPair {
                key: pair.key.clone(),
                value: pair.value.clone(),
            })
            .collect(),
    }
}

fn tiered_source(tier: &TierText) -> TieredSource {
    TieredSource {
        base: tier_mark(tier.base()),
        retracted: tier
            .retracted()
            .then(|| Mark::new(Tone::Red, wording::RETRACTED)),
        withdrawn: tier
            .withdrawn()
            .then(|| Mark::new(Tone::Red, wording::WITHDRAWN)),
        also: tier
            .also()
            .iter()
            .map(|also| Mark::new(Tone::Quiet, &wording::also_tier(*also)))
            .collect(),
    }
}

fn tier_mark(tier: Tier) -> Mark {
    let (tone, pip) = match tier {
        Tier::One => (Tone::Accent, Pip::Filled),
        Tier::Two => (Tone::Strong, Pip::Hollow),
        Tier::Three => (Tone::Quiet, Pip::Faded),
    };
    Mark {
        pip: Some(pip),
        detail: Some(wording::tier_meaning(tier).to_owned()),
        ..Mark::new(tone, wording::tier_label(tier))
    }
}

fn checklist_item(item: &ItemReading) -> ChecklistItem {
    ChecklistItem {
        checked: item.ticked,
        tag: Some(wording::focus_area_tag(item.focus_area.0)),
        text: Text::plain(&item.question),
        meta: if item.other_rounds.is_empty() {
            Vec::new()
        } else {
            vec![Text::plain(&wording::also_asked(&item.other_rounds))]
        },
        chips: item.pairs.iter().map(pair_chip).collect(),
    }
}

fn pair_chip(pair: &PairReading) -> Mark {
    let (tone, pip) = match pair.state {
        PairState::Researched => (Tone::Accent, Pip::Filled),
        PairState::Outstanding => (Tone::Neutral, Pip::Hollow),
        PairState::Skipped => (Tone::Quiet, Pip::Faded),
    };
    Mark {
        pip: Some(pip),
        detail: Some(wording::pair_state(pair.state).to_owned()),
        href: pair.finding_paths.first().cloned(),
        ..Mark::new(tone, &pair.profile)
    }
}

fn status_mark(status: SetStatus) -> Mark {
    let stage = SetStatus::ALL
        .iter()
        .position(|lifecycle| *lifecycle == status)
        .and_then(|at| Stage::at(at + 1));
    Mark::new(
        stage.map_or(Tone::Neutral, Tone::Stage),
        wording::status_label(status),
    )
}

fn member_status_mark(status: &MemberStatus) -> Mark {
    match status {
        MemberStatus::Lifecycle(status) => status_mark(*status),
        MemberStatus::Other(status) => Mark::new(Tone::Neutral, status),
    }
}

fn titled(title: Option<&str>, path: &str) -> String {
    title.map_or_else(|| file_name(path).to_owned(), str::to_owned)
}

fn coverage_mark(coverage: &Coverage) -> Mark {
    let tone = match coverage {
        Coverage::Answered => Tone::Green,
        Coverage::Partial => Tone::Amber,
        Coverage::Unrecognised(_) => Tone::Neutral,
    };
    Mark::new(tone, &wording::coverage(coverage))
}

fn stale_mark(staleness: Option<&Staleness>) -> Option<Mark> {
    let cause = staleness?.causes.first()?;
    Some(Mark {
        detail: Some(wording::stale_detail(*cause)),
        ..Mark::new(Tone::Amber, wording::STALE)
    })
}

fn labelled_link(label: &str, path: &str) -> Entry {
    Entry {
        label: Some(Text::plain(label)),
        path: Some(path.to_owned()),
        ..Entry::link(path)
    }
}

fn empty_note(wording: &EmptyWording) -> Entry {
    Entry {
        label: Some(Text::plain(&wording.title)),
        ..Entry::note(vec![Text::plain(&wording.body)])
    }
}

fn empty_state(wording: &EmptyWording) -> EmptyState {
    EmptyState {
        title: wording.title.clone(),
        body: Text::plain(&wording.body),
    }
}

fn entries_section(
    title: &str,
    count: Option<u32>,
    note: Option<Text>,
    entries: Vec<Entry>,
) -> Section {
    Section {
        title: title.to_owned(),
        count,
        note,
        empty: None,
        content: SectionContent::Entries(entries),
    }
}

fn counted(count: usize) -> Option<u32> {
    u32::try_from(count).ok().filter(|count| *count > 0)
}

fn token(style: TokenStyle, text: &str) -> Token {
    Token {
        style,
        text: text.to_owned(),
    }
}

fn file_name(path: &str) -> &str {
    path.rsplit('/').next().unwrap_or(path)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn spanning(first_line: usize, last_line: usize) -> Replacement {
        Replacement {
            first_line,
            last_line,
            block: Block::Checklist(Checklist {
                summary: None,
                groups: Vec::new(),
            }),
        }
    }

    fn spans(replacements: &[Replacement]) -> Vec<(usize, usize)> {
        replacements
            .iter()
            .map(|replacement| (replacement.first_line, replacement.last_line))
            .collect()
    }

    #[test]
    fn spans_that_touch_without_sharing_a_line_are_both_kept() {
        let kept = without_overlaps([spanning(1, 4), spanning(5, 9)]);

        assert_eq!(spans(&kept), [(1, 4), (5, 9)]);
    }

    #[test]
    fn of_spans_sharing_one_line_the_earlier_candidate_is_kept() {
        let kept = without_overlaps([spanning(5, 9), spanning(1, 5)]);

        assert_eq!(spans(&kept), [(5, 9)]);
    }

    #[test]
    fn the_kept_are_ordered_by_their_first_line() {
        let kept = without_overlaps([spanning(7, 9), spanning(1, 3)]);

        assert_eq!(spans(&kept), [(1, 3), (7, 9)]);
    }
}
