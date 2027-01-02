//! The research domain's reading of a topic-research set: every fact its
//! topic page shows.

pub mod outline_presence;
pub mod summary;

use std::ops::RangeInclusive;

use crate::topic::counts::StoredCount;
use crate::topic::coverage::Coverage;
use crate::topic::finding_order::finding_order;
use crate::topic::focus_area::FindingPlace;
use crate::topic::focus_area::FocusAreaIndex;
use crate::topic::focus_area::FocusAreas;
use crate::topic::layout::entry::LevelNoteEntry;
use crate::topic::layout::entry::MisnamedExtension;
use crate::topic::layout::entry::NameRemedy;
use crate::topic::layout::kind::TopicMemberKind;
use crate::topic::layout::lineage::Lineage;
use crate::topic::level::Level;
use crate::topic::lifecycle::Manifest;
use crate::topic::lifecycle::ManifestStanding;
use crate::topic::lifecycle::SetStatus;
use crate::topic::member::Member;
use crate::topic::opening::opening_member;
use crate::topic::pair_state::FocusAreaPair;
use crate::topic::pair_state::PairState;
use crate::topic::pair_state::PairStates;
use crate::topic::question::UnicodeText;
use crate::topic::reading::outline_presence::OutlinePresence;
use crate::topic::reading::summary::OutlineSummary;
use crate::topic::recognition::Recognitions;
use crate::topic::recognition::UnrecognisedReason;
use crate::topic::round_documents::BriefStanding;
use crate::topic::round_documents::OutlineStanding;
use crate::topic::round_documents::OutlineText;
use crate::topic::round_documents::RoundDocuments;
use crate::topic::staleness::Staleness;
use crate::topic::title::set_title;
use crate::topic::tree::Depth;

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct TopicReading {
    pub title: String,
    pub manifest: ManifestReading,
    pub brief: Option<BriefStanding>,
    pub outline: Option<OutlineStanding>,
    pub outline_presence: OutlinePresence,
    pub summary: OutlineSummary,
    pub rounds: Vec<RoundReading>,
    pub round_lines: Option<RangeInclusive<usize>>,
    pub focus_areas: Vec<FocusAreaReading>,
    pub unmatched_findings: Vec<UnmatchedFindingReading>,
    pub finding_count: usize,
    pub unrecognised_members: Vec<UnrecognisedMemberReading>,
    pub synthesis: Option<SynthesisReading>,
    pub reports: Vec<ReportReading>,
    pub members: Vec<MemberReading>,
    pub opening_member: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ManifestReading {
    pub path: String,
    pub standing: ManifestStanding,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct RoundReading {
    pub number: Option<u32>,
    pub items: Vec<ItemReading>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ItemReading {
    pub question: String,
    pub ticked: bool,
    pub focus_area: FocusAreaIndex,
    pub other_rounds: Vec<u32>,
    pub pairs: Vec<PairReading>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct PairReading {
    pub profile: String,
    pub state: PairState,
    pub finding_paths: Vec<String>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct FocusAreaReading {
    pub question: String,
    pub rounds: Vec<u32>,
    pub findings: Vec<FocusAreaFindingReading>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct FindingReading {
    pub path: String,
    pub round: Option<u32>,
    pub profile: Option<String>,
    pub depth: Depth,
    pub level_notes: Vec<LevelNoteReading>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct FocusAreaFindingReading {
    pub finding: FindingReading,
    pub unassigned_profile: bool,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct UnmatchedFindingReading {
    pub finding: FindingReading,
    pub question: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct LevelNoteReading {
    pub path: String,
    pub title: Option<String>,
    pub lineage: Lineage,
    pub level: Level,
    pub question: Option<String>,
    pub follow_ups: Vec<String>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct UnrecognisedMemberReading {
    pub path: String,
    pub reason: UnrecognisedReason,
    pub remedy: Option<NameRemedy>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct SynthesisReading {
    pub path: String,
    pub staleness: Option<Staleness>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ReportReading {
    pub path: String,
    pub title: Option<String>,
    pub question: Option<String>,
    pub staleness: Option<Staleness>,
    pub coverage: Option<Coverage>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct MemberReading {
    pub path: String,
    pub role: MemberRole,
    pub title: Option<String>,
    pub day: Option<String>,
    pub status: Option<MemberStatus>,
    pub coverage: Option<Coverage>,
    pub staleness: Option<Staleness>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum MemberRole {
    Manifest,
    Recognised(TopicMemberKind),
    Unrecognised {
        reason: UnrecognisedReason,
        remedy: Option<NameRemedy>,
    },
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum MemberStatus {
    Lifecycle(SetStatus),
    Other(String),
}

impl MemberStatus {
    fn named(name: String) -> Self {
        SetStatus::named(&name).map_or(Self::Other(name), Self::Lifecycle)
    }
}

const DAY: &str = "YYYY-MM-DD";

fn day_of(date: &str) -> String {
    date.chars().take(DAY.len()).collect()
}

impl TopicReading {
    #[must_use]
    pub fn of(
        set_id: &str,
        root: &Member,
        recognitions: &Recognitions,
        outline: OutlineText,
        unicode: &dyn UnicodeText,
    ) -> Self {
        let standing = ManifestStanding::read(root);
        let trusted = match &standing {
            ManifestStanding::Trusted(manifest) => Some(manifest),
            ManifestStanding::Untrusted(_) => None,
        };
        let root_names: Vec<String> = recognitions
            .members()
            .iter()
            .map(|member| member.path.clone())
            .filter(|path| !path.contains('/'))
            .collect();
        let documents = RoundDocuments::of(recognitions, outline, &root_names);
        let focus_areas = FocusAreas::of(documents.outline(), unicode);
        let placed = placed_findings(recognitions, &focus_areas, unicode);
        let pair_states =
            PairStates::of(&focus_areas, &placed, documents.brief_profiles());
        let finding = |member: &Member| finding_reading(member, recognitions);
        let finding_count = placed.len();
        Self {
            title: set_title(&standing, set_id),
            brief: documents.brief_standing().cloned(),
            outline: documents.outline_standing().cloned(),
            outline_presence: OutlinePresence::of(
                documents.outline_standing(),
                finding_count,
            ),
            summary: OutlineSummary::of(documents.outline(), &pair_states),
            rounds: round_readings(&focus_areas, &pair_states),
            round_lines: documents.outline().round_lines(),
            focus_areas: focus_area_readings(&focus_areas, &placed, &finding),
            unmatched_findings: unmatched_finding_readings(&placed, &finding),
            finding_count,
            unrecognised_members: recognitions
                .unrecognised()
                .into_iter()
                .map(|unrecognised| UnrecognisedMemberReading {
                    path: unrecognised.member.path.clone(),
                    reason: unrecognised.reason.clone(),
                    remedy: extension_remedy(
                        unrecognised.member,
                        unrecognised.reason,
                        recognitions,
                    ),
                })
                .collect(),
            synthesis: synthesis_reading(recognitions, trusted),
            reports: report_readings(recognitions, trusted),
            members: member_readings(root, recognitions, trusted),
            opening_member: opening_member(
                &standing,
                recognitions.members(),
                &root.path,
            ),
            manifest: ManifestReading {
                path: root.path.clone(),
                standing,
            },
        }
    }
}

fn placed_findings<'m>(
    recognitions: &'m Recognitions,
    focus_areas: &FocusAreas<'_>,
    unicode: &dyn UnicodeText,
) -> Vec<(&'m Member, FindingPlace)> {
    let mut placed: Vec<(&Member, FindingPlace)> = recognitions
        .recognised(TopicMemberKind::Finding)
        .map(|finding| {
            let fields = finding.fields();
            let place = focus_areas.place(
                fields.and_then(|fields| fields.question.as_deref()),
                fields.and_then(|fields| fields.source_profile.as_deref()),
                unicode,
            );
            (finding, place)
        })
        .collect();
    placed.sort_by(|(a, _), (b, _)| finding_order(a, b));
    placed
}

fn round_readings(
    focus_areas: &FocusAreas<'_>,
    pair_states: &PairStates<'_>,
) -> Vec<RoundReading> {
    let areas: Vec<_> = focus_areas.iter().collect();
    focus_areas
        .rounds()
        .map(|round| RoundReading {
            number: round.number,
            items: round
                .items
                .iter()
                .map(|placed| {
                    let item = placed.item;
                    let asked_in = areas
                        .get(placed.focus_area.0)
                        .map_or(&[][..], |area| area.rounds());
                    ItemReading {
                        question: item.question.clone(),
                        ticked: item.ticked(),
                        focus_area: placed.focus_area,
                        other_rounds: asked_in
                            .iter()
                            .copied()
                            .filter(|asked| Some(*asked) != item.round())
                            .collect(),
                        pairs: item
                            .profiles()
                            .into_iter()
                            .filter_map(|profile| {
                                let pair = FocusAreaPair {
                                    focus_area: placed.focus_area,
                                    profile: profile.to_owned(),
                                };
                                Some(PairReading {
                                    state: pair_states.state(&pair)?,
                                    finding_paths: pair_states
                                        .findings(&pair)
                                        .iter()
                                        .map(|finding| finding.path.clone())
                                        .collect(),
                                    profile: pair.profile,
                                })
                            })
                            .collect(),
                    }
                })
                .collect(),
        })
        .collect()
}

fn focus_area_readings(
    focus_areas: &FocusAreas<'_>,
    placed: &[(&Member, FindingPlace)],
    finding: &dyn Fn(&Member) -> FindingReading,
) -> Vec<FocusAreaReading> {
    focus_areas
        .iter()
        .enumerate()
        .map(|(at, area)| FocusAreaReading {
            question: area.question().to_owned(),
            rounds: area.rounds().to_vec(),
            findings: placed
                .iter()
                .filter_map(|(member, place)| match place {
                    FindingPlace::InFocusArea {
                        index,
                        unassigned_profile,
                    } if *index == FocusAreaIndex(at) => {
                        Some(FocusAreaFindingReading {
                            finding: finding(member),
                            unassigned_profile: *unassigned_profile,
                        })
                    }
                    FindingPlace::InFocusArea { .. }
                    | FindingPlace::Unmatched => None,
                })
                .collect(),
        })
        .collect()
}

fn unmatched_finding_readings(
    placed: &[(&Member, FindingPlace)],
    finding: &dyn Fn(&Member) -> FindingReading,
) -> Vec<UnmatchedFindingReading> {
    let mut unmatched: Vec<UnmatchedFindingReading> = placed
        .iter()
        .filter(|(_, place)| *place == FindingPlace::Unmatched)
        .map(|(member, _)| UnmatchedFindingReading {
            finding: finding(member),
            question: member
                .fields()
                .and_then(|fields| fields.question.clone()),
        })
        .collect();
    unmatched.sort_by(|a, b| a.finding.path.cmp(&b.finding.path));
    unmatched
}

fn finding_reading(
    member: &Member,
    recognitions: &Recognitions,
) -> FindingReading {
    let fields = member.fields();
    FindingReading {
        path: member.path.clone(),
        round: match fields.map(|fields| &fields.round) {
            Some(StoredCount::Count(round)) => Some(*round),
            Some(StoredCount::Missing | StoredCount::Unreadable(_)) | None => {
                None
            }
        },
        profile: fields.and_then(|fields| fields.source_profile.clone()),
        depth: fields.map(|fields| fields.depth).unwrap_or_default(),
        level_notes: recognitions
            .level_notes_of(member)
            .into_iter()
            .filter_map(level_note_reading)
            .collect(),
    }
}

fn level_note_reading(note: &Member) -> Option<LevelNoteReading> {
    let lineage = LevelNoteEntry::at(&note.path)?.lineage;
    let fields = note.fields();
    Some(LevelNoteReading {
        path: note.path.clone(),
        title: fields.and_then(|fields| fields.title.clone()),
        level: Level::of(
            fields.map_or(&StoredCount::Missing, |fields| &fields.level),
            &lineage,
        ),
        lineage,
        question: fields.and_then(|fields| fields.question.clone()),
        follow_ups: fields
            .and_then(|fields| fields.follow_ups.clone())
            .unwrap_or_default(),
    })
}

fn synthesis_reading(
    recognitions: &Recognitions,
    trusted: Option<&Manifest>,
) -> Option<SynthesisReading> {
    let synthesis =
        recognitions.recognised(TopicMemberKind::Synthesis).next()?;
    Some(SynthesisReading {
        path: synthesis.path.clone(),
        staleness: staleness_of(synthesis, TopicMemberKind::Synthesis, trusted),
    })
}

fn report_readings(
    recognitions: &Recognitions,
    trusted: Option<&Manifest>,
) -> Vec<ReportReading> {
    let mut reports: Vec<ReportReading> = recognitions
        .recognised(TopicMemberKind::Report)
        .map(|report| {
            let fields = report.fields();
            ReportReading {
                path: report.path.clone(),
                title: fields.and_then(|fields| fields.title.clone()),
                question: fields.and_then(|fields| fields.question.clone()),
                staleness: staleness_of(
                    report,
                    TopicMemberKind::Report,
                    trusted,
                ),
                coverage: fields.and_then(|fields| fields.coverage.clone()),
            }
        })
        .collect();
    reports.sort_by(|a, b| a.path.cmp(&b.path));
    reports
}

fn rounds_covered(member: &Member) -> &StoredCount {
    member
        .fields()
        .map_or(&StoredCount::Missing, |fields| &fields.rounds_covered)
}

fn staleness_of(
    member: &Member,
    kind: TopicMemberKind,
    trusted: Option<&Manifest>,
) -> Option<Staleness> {
    let manifest = trusted?;
    let covered = rounds_covered(member);
    match kind {
        TopicMemberKind::Synthesis => {
            Some(Staleness::of_synthesis(manifest, covered))
        }
        TopicMemberKind::Report => {
            Some(Staleness::of_report(manifest, covered))
        }
        TopicMemberKind::Brief
        | TopicMemberKind::Outline
        | TopicMemberKind::Finding
        | TopicMemberKind::LevelNote => None,
    }
}

fn extension_remedy(
    member: &Member,
    reason: &UnrecognisedReason,
    recognitions: &Recognitions,
) -> Option<NameRemedy> {
    let UnrecognisedReason::Misnamed { .. } = reason else {
        return None;
    };
    let (directory, name) = member.path.rsplit_once('/')?;
    let siblings: Vec<String> = recognitions
        .members()
        .iter()
        .filter_map(|sibling| sibling.path.rsplit_once('/'))
        .filter(|(sibling_directory, _)| *sibling_directory == directory)
        .map(|(_, sibling)| sibling.to_owned())
        .collect();
    MisnamedExtension::of(directory, name, &siblings)
        .map(|misnamed| misnamed.remedy().clone())
}

fn member_readings(
    root: &Member,
    recognitions: &Recognitions,
    trusted: Option<&Manifest>,
) -> Vec<MemberReading> {
    let manifest = std::iter::once((root, MemberRole::Manifest));
    let judged = recognitions.judgements().map(|(member, recognition)| {
        let role = recognition.map_or_else(
            |reason| MemberRole::Unrecognised {
                reason: reason.clone(),
                remedy: extension_remedy(member, reason, recognitions),
            },
            MemberRole::Recognised,
        );
        (member, role)
    });
    let mut members: Vec<MemberReading> = manifest
        .chain(judged)
        .map(|(member, role)| {
            let fields = member.fields();
            let kind = match &role {
                MemberRole::Recognised(kind) => Some(*kind),
                MemberRole::Manifest | MemberRole::Unrecognised { .. } => None,
            };
            MemberReading {
                path: member.path.clone(),
                title: fields.and_then(|fields| fields.title.clone()),
                day: fields
                    .and_then(|fields| fields.date.as_deref())
                    .map(day_of),
                status: trusted
                    .and(fields)
                    .and_then(|fields| fields.status.clone())
                    .map(MemberStatus::named),
                coverage: (kind == Some(TopicMemberKind::Report))
                    .then(|| fields.and_then(|fields| fields.coverage.clone()))
                    .flatten(),
                staleness: kind
                    .and_then(|kind| staleness_of(member, kind, trusted)),
                role,
            }
        })
        .collect();
    members.sort_by(|a, b| a.path.cmp(&b.path));
    members
}
