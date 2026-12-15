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
use corpus::set::page::Replacement;
use corpus::set::page::Reveal;
use corpus::set::page::Section;
use corpus::set::page::SectionContent;
use corpus::set::page::SetPageDocument;
use corpus::set::page::Stage;
use corpus::set::page::Text;
use corpus::set::page::Token;
use corpus::set::page::TokenStyle;
use corpus::set::page::Tone;
use research::topic::coverage::Coverage;
use research::topic::layout::kind::RoundDocument;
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
use research::topic::reading::PairReading;
use research::topic::reading::ReportReading;
use research::topic::reading::TopicReading;
use research::topic::round_documents::BriefStanding;
use research::topic::round_documents::OutlineStanding;
use research::topic::round_documents::UnreadDocument;
use research::topic::staleness::Staleness;

use crate::wording;
use crate::wording::EmptyWording;

#[must_use]
pub fn topic_page(reading: &TopicReading) -> SetPageDocument {
    let page = Page { reading };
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
            Some(BriefStanding::Unrecognised(UnreadDocument {
                path,
                reason,
                remedy,
                ..
            })) => Entry::note(vec![wording::brief_unrecognised(
                path,
                &wording::document_remedy(RoundDocument::Brief, reason, remedy),
            )]),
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
            Some(OutlineStanding::Unrecognised(UnreadDocument {
                path,
                reason,
                remedy,
                ..
            })) => vec![Entry::note(vec![wording::outline_unrecognised(
                path,
                &wording::document_remedy(
                    RoundDocument::Outline,
                    reason,
                    remedy,
                ),
            )])],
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
                            let mut entry = self.finding(&placed.finding);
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
                        ..self.finding(&unmatched.finding)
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
                        notes: vec![Text::plain(&wording::reason(
                            &member.reason,
                        ))],
                        ..Entry::link(&member.path)
                    })
                    .collect(),
            )
        })
    }

    fn finding(&self, finding: &FindingReading) -> Entry {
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
                .map(|note| self.level_note(note))
                .collect(),
            ..Entry::link(&finding.path)
        }
    }

    fn level_note(&self, note: &LevelNoteReading) -> Entry {
        let label = note
            .question
            .clone()
            .unwrap_or_else(|| self.title_of(&note.path));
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
            .unwrap_or_else(|| self.title_of(&report.path));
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

    fn title_of(&self, path: &str) -> String {
        self.reading
            .members
            .iter()
            .find(|member| member.path == path)
            .and_then(|member| member.title.clone())
            .unwrap_or_else(|| file_name(path).to_owned())
    }

    fn member(&self, member: &MemberReading) -> MemberPresentation {
        let report = self
            .reading
            .reports
            .iter()
            .find(|report| report.path == member.path);
        MemberPresentation {
            path: member.path.clone(),
            title: Some(self.title_of(&member.path)),
            marks: self.member_marks(member, report),
            notes: report.map(|_| self.report_notes()).unwrap_or_default(),
            body: self.body_of(&member.path),
        }
    }

    fn member_marks(
        &self,
        member: &MemberReading,
        report: Option<&ReportReading>,
    ) -> Vec<Mark> {
        let unrecognised = self
            .reading
            .unrecognised_members
            .iter()
            .find(|unrecognised| unrecognised.path == member.path)
            .map(|unrecognised| Mark {
                detail: Some(wording::reason(&unrecognised.reason)),
                ..Mark::new(Tone::Red, wording::UNRECOGNISED_MARK)
            });
        let kind = if member.path == self.reading.manifest.path {
            Some(MANIFEST_KIND)
        } else {
            member.kind.map(TopicMemberKind::name)
        }
        .map(|kind| Mark::new(Tone::Neutral, kind));
        let status = self
            .trusted()
            .and(member.status.as_deref())
            .map(member_status_mark);
        let synthesis = self
            .reading
            .synthesis
            .as_ref()
            .filter(|synthesis| synthesis.path == member.path)
            .and_then(|synthesis| stale_mark(synthesis.staleness.as_ref()));
        let date = member.date.as_deref().map(|date| {
            Mark::new(Tone::Neutral, &date.chars().take(10).collect::<String>())
        });
        [unrecognised, kind, status]
            .into_iter()
            .chain(report.map_or_else(Vec::new, |report| {
                Self::report_marks(report).into_iter().map(Some).collect()
            }))
            .chain([synthesis, date])
            .flatten()
            .collect()
    }

    fn body_of(&self, path: &str) -> MemberBody {
        match &self.reading.outline {
            Some(OutlineStanding::Recognised {
                path: outline,
                readable,
            }) if outline == path => {
                if *readable {
                    MemberBody {
                        replacements: self.checklist().into_iter().collect(),
                        unreadable: None,
                    }
                } else {
                    MemberBody {
                        replacements: Vec::new(),
                        unreadable: Some(Notice {
                            tone: NoticeTone::Neutral,
                            title: None,
                            body: wording::outline_unreadable(path),
                            link: None,
                        }),
                    }
                }
            }
            Some(_) | None => MemberBody::default(),
        }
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

fn member_status_mark(status: &str) -> Mark {
    SetStatus::named(status)
        .map_or_else(|| Mark::new(Tone::Neutral, status), status_mark)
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
