use research::topic::coverage::Coverage;
use research::topic::focus_area::FocusAreaIndex;
use research::topic::layout::entry::NameRemedy;
use research::topic::layout::kind::RoundDocument;
use research::topic::layout::kind::TopicMemberKind;
use research::topic::layout::lineage::Lineage;
use research::topic::level::Level;
use research::topic::lifecycle::Manifest;
use research::topic::lifecycle::ManifestFault;
use research::topic::lifecycle::ManifestStanding;
use research::topic::lifecycle::SetStatus;
use research::topic::member::Member;
use research::topic::pair_state::PairState;
use research::topic::question::UnicodeText;
use research::topic::reading::outline_presence::OutlinePresence;
use research::topic::reading::FindingReading;
use research::topic::reading::MemberRole;
use research::topic::reading::MemberStatus;
use research::topic::reading::PairReading;
use research::topic::reading::TopicReading;
use research::topic::reading::UnrecognisedMemberReading;
use research::topic::recognition::Recognitions;
use research::topic::recognition::UnrecognisedReason;
use research::topic::round_documents::BriefStanding;
use research::topic::round_documents::DocumentRemedy;
use research::topic::round_documents::OutlineStanding;
use research::topic::round_documents::OutlineText;
use research::topic::round_documents::UnreadDocument;
use research::topic::staleness::StaleCause;
use research::topic::staleness::Staleness;
use research::topic::tree::Depth;

const SET_ID: &str = "llm-agent-planning";
const ROOT: &str = "manifest.md";

struct Plain;

impl UnicodeText for Plain {
    fn fold(&self, text: &str) -> String {
        text.to_owned()
    }

    fn is_hidden(&self, character: char) -> bool {
        character.is_control()
    }
}

fn member(path: &str, text: &str) -> Member {
    Member::of(
        path,
        &corpus_adapters::document::parse(text.as_bytes()).state,
    )
}

fn document(frontmatter: &str) -> String {
    format!("---\n{frontmatter}\n---\n\nBody.\n")
}

fn manifest(status: &str, primary: &str, round_count: u32) -> String {
    document(&format!(
        "kind: manifest\ntitle: LLM Agent Planning\nstatus: {status}\n\
         primary: {primary}\nround_count: {round_count}"
    ))
}

fn brief(profiles: &str) -> String {
    document(&format!("kind: brief\nsource_profiles: [{profiles}]"))
}

fn outline(rounds: &str) -> String {
    format!("---\nkind: outline\n---\n\nRounds.\n\n{rounds}")
}

fn finding(question: &str, profile: &str, round: u32) -> String {
    document(&format!(
        "kind: finding\nquestion: \"{question}\"\nsource_profile: {profile}\n\
         round: {round}"
    ))
}

fn covering(kind: &str, rounds_covered: u32, extra: &str) -> String {
    document(&format!(
        "kind: {kind}\nrounds_covered: {rounds_covered}\n{extra}"
    ))
}

fn read_with(
    files: &[(&str, String)],
    outline_text: OutlineText,
) -> TopicReading {
    let root = files
        .iter()
        .find(|(path, _)| *path == ROOT)
        .map_or_else(|| member(ROOT, ""), |(path, text)| member(path, text));
    let members: Vec<Member> = files
        .iter()
        .filter(|(path, _)| *path != ROOT)
        .map(|(path, text)| member(path, text))
        .collect();
    TopicReading::of(
        SET_ID,
        &root,
        &Recognitions::of(&members),
        outline_text,
        &Plain,
    )
}

fn read(files: &[(&str, String)]) -> TopicReading {
    let outline_text = files
        .iter()
        .find(|(path, _)| *path == "outline.md")
        .map_or(OutlineText::Absent, |(_, text)| {
            OutlineText::Read(text.clone())
        });
    read_with(files, outline_text)
}

const fn trusted(reading: &TopicReading) -> Option<&Manifest> {
    match &reading.manifest.standing {
        ManifestStanding::Trusted(manifest) => Some(manifest),
        ManifestStanding::Untrusted(_) => None,
    }
}

fn paths(findings: &[FindingReading]) -> Vec<&str> {
    findings
        .iter()
        .map(|finding| finding.path.as_str())
        .collect()
}

fn area_paths(reading: &TopicReading, at: usize) -> Vec<&str> {
    reading.focus_areas[at]
        .findings
        .iter()
        .map(|placed| placed.finding.path.as_str())
        .collect()
}

fn unmatched_paths(reading: &TopicReading) -> Vec<&str> {
    reading
        .unmatched_findings
        .iter()
        .map(|unmatched| unmatched.finding.path.as_str())
        .collect()
}

fn pair_states(
    reading: &TopicReading,
    round: usize,
    item: usize,
) -> Vec<(&str, PairState)> {
    reading.rounds[round].items[item]
        .pairs
        .iter()
        .map(|pair| (pair.profile.as_str(), pair.state))
        .collect()
}

fn causes(staleness: Option<&Staleness>) -> Option<&[StaleCause]> {
    Some(staleness?.causes.as_slice())
}

fn criterion_one() -> Vec<(&'static str, String)> {
    vec![
        (ROOT, manifest("researching", "synthesis.md", 2)),
        ("brief.md", brief("web, openalex")),
        (
            "outline.md",
            outline(
                "## Round 1\n- [x] Q1? — profiles: web, openalex\n\
                 - [ ] Q2? — profiles: web, openalex\n",
            ),
        ),
        ("findings/01-q1-web.md", finding("Q1?", "web", 1)),
        ("findings/01-q1-openalex.md", finding("Q1?", "openalex", 1)),
        ("findings/02-other-web.md", finding("Other?", "web", 1)),
        ("synthesis.md", covering("synthesis", 1, "")),
        ("reports/q1.md", covering("report", 1, "question: Q1?")),
    ]
}

#[test]
fn a_reopened_set_mid_round_reads_as_criterion_one() {
    let reading = read(&criterion_one());

    assert_eq!(reading.rounds.len(), 1);
    assert_eq!(reading.rounds[0].number, Some(1));
    let ticks: Vec<bool> = reading.rounds[0]
        .items
        .iter()
        .map(|item| item.ticked)
        .collect();
    assert_eq!(ticks, [true, false]);
    assert_eq!(
        reading.rounds[0].items[0].pairs,
        [
            PairReading {
                profile: "web".to_owned(),
                state: PairState::Researched,
                finding_paths: vec!["findings/01-q1-web.md".to_owned()],
            },
            PairReading {
                profile: "openalex".to_owned(),
                state: PairState::Researched,
                finding_paths: vec!["findings/01-q1-openalex.md".to_owned()],
            },
        ]
    );
    assert_eq!(
        pair_states(&reading, 0, 1),
        [
            ("web", PairState::Outstanding),
            ("openalex", PairState::Outstanding)
        ]
    );
    assert_eq!(
        area_paths(&reading, 0),
        ["findings/01-q1-openalex.md", "findings/01-q1-web.md"]
    );
    assert_eq!(unmatched_paths(&reading), ["findings/02-other-web.md"]);
    assert_eq!(
        trusted(&reading).map(|manifest| (manifest.status, manifest.reopened)),
        Some((SetStatus::Researching, true))
    );
    let behind = StaleCause::BehindRounds {
        rounds_covered: 1,
        manifest_round_count: 2,
    };
    assert_eq!(
        causes(
            reading
                .synthesis
                .as_ref()
                .and_then(|s| s.staleness.as_ref())
        ),
        Some(&[behind, StaleCause::WrittenBeforeReopening][..])
    );
    assert_eq!(
        causes(reading.reports[0].staleness.as_ref()),
        Some(&[behind][..])
    );
}

#[test]
fn a_synthesised_set_covering_every_round_marks_nothing() {
    let mut files = criterion_one();
    files[0].1 = manifest("synthesised", "synthesis.md", 2);
    files[6].1 = covering("synthesis", 2, "");
    files[7].1 = covering("report", 2, "question: Q1?");

    let reading = read(&files);

    assert_eq!(
        trusted(&reading).map(|manifest| manifest.reopened),
        Some(false)
    );
    assert_eq!(
        causes(
            reading
                .synthesis
                .as_ref()
                .and_then(|s| s.staleness.as_ref())
        ),
        Some(&[][..])
    );
    assert_eq!(causes(reading.reports[0].staleness.as_ref()), Some(&[][..]));
}

#[test]
fn a_reopened_set_marks_the_synthesis_but_not_the_report() {
    let mut files = criterion_one();
    files[6].1 = covering("synthesis", 2, "");
    files[7].1 = covering("report", 2, "question: Q1?");

    let reading = read(&files);

    assert_eq!(
        causes(
            reading
                .synthesis
                .as_ref()
                .and_then(|s| s.staleness.as_ref())
        ),
        Some(&[StaleCause::WrittenBeforeReopening][..])
    );
    assert_eq!(causes(reading.reports[0].staleness.as_ref()), Some(&[][..]));
}

#[test]
fn a_set_behind_by_a_round_marks_both() {
    let mut files = criterion_one();
    files[0].1 = manifest("synthesised", "synthesis.md", 3);
    files[6].1 = covering("synthesis", 2, "");
    files[7].1 = covering("report", 2, "question: Q1?");

    let reading = read(&files);

    let behind = StaleCause::BehindRounds {
        rounds_covered: 2,
        manifest_round_count: 3,
    };
    assert_eq!(
        causes(
            reading
                .synthesis
                .as_ref()
                .and_then(|s| s.staleness.as_ref())
        ),
        Some(&[behind][..])
    );
    assert_eq!(
        causes(reading.reports[0].staleness.as_ref()),
        Some(&[behind][..])
    );
}

fn one_item(
    item: &str,
    findings: &[(&'static str, String)],
) -> Vec<(&'static str, String)> {
    let mut files = vec![
        (ROOT, manifest("researching", "brief.md", 1)),
        ("brief.md", brief("web, openalex")),
        ("outline.md", outline(&format!("## Round 1\n{item}\n"))),
    ];
    files.extend(findings.iter().cloned());
    files
}

#[test]
fn an_openalex_finding_under_a_web_only_item_belongs_and_is_unassigned() {
    let reading = read(&one_item(
        "- [ ] Q1? — profiles: web",
        &[("findings/01-q1-openalex.md", finding("Q1?", "openalex", 1))],
    ));

    assert!(reading.unmatched_findings.is_empty());
    assert_eq!(area_paths(&reading, 0), ["findings/01-q1-openalex.md"]);
    assert!(reading.focus_areas[0].findings[0].unassigned_profile);
    assert_eq!(
        pair_states(&reading, 0, 0),
        [("web", PairState::Outstanding)]
    );
}

#[test]
fn two_web_findings_for_one_question_both_belong() {
    let reading = read(&one_item(
        "- [ ] Q1? — profiles: web",
        &[
            ("findings/01-q1-web.md", finding("Q1?", "web", 1)),
            ("findings/02-q1-web.md", finding("Q1?", "web", 1)),
        ],
    ));

    assert_eq!(
        area_paths(&reading, 0),
        ["findings/01-q1-web.md", "findings/02-q1-web.md"]
    );
    assert!(reading.focus_areas[0]
        .findings
        .iter()
        .all(|placed| !placed.unassigned_profile));
}

#[test]
fn a_finding_with_an_unknown_field_is_recognised_as_any_other() {
    let reading = read(&one_item(
        "- [ ] Q1? — profiles: web",
        &[(
            "findings/01-q1-web.md",
            document(
                "kind: finding\nquestion: Q1?\nsource_profile: web\n\
                 round: 1\nstate: superseded",
            ),
        )],
    ));

    assert_eq!(area_paths(&reading, 0), ["findings/01-q1-web.md"]);
    assert!(reading.unrecognised_members.is_empty());
}

#[test]
fn each_profiles_separator_assigns_the_named_profiles() {
    for separator in ["—", "–", "--"] {
        let reading = read(&one_item(
            &format!("- [ ] Q1? {separator} profiles: web, arxiv"),
            &[],
        ));

        let profiles: Vec<&str> = pair_states(&reading, 0, 0)
            .into_iter()
            .map(|(profile, _)| profile)
            .collect();
        assert_eq!(profiles, ["web", "arxiv"], "{separator}");
    }
}

#[test]
fn an_item_with_no_profiles_suffix_assigns_web() {
    let reading = read(&one_item("- [ ] Q1?", &[]));

    assert_eq!(
        pair_states(&reading, 0, 0),
        [("web", PairState::Outstanding)]
    );
}

#[test]
fn a_profile_the_brief_omits_is_skipped_until_a_finding_answers_it() {
    let item = "- [ ] Q1? — profiles: web, openalex, arxiv";
    let answered = [
        ("findings/01-q1-web.md", finding("Q1?", "web", 1)),
        ("findings/01-q1-openalex.md", finding("Q1?", "openalex", 1)),
    ];

    let reading = read(&one_item(item, &answered));
    assert_eq!(
        pair_states(&reading, 0, 0),
        [
            ("web", PairState::Researched),
            ("openalex", PairState::Researched),
            ("arxiv", PairState::Skipped),
        ]
    );

    let mut with_arxiv = answered.to_vec();
    with_arxiv.push(("findings/01-q1-arxiv.md", finding("Q1?", "arxiv", 1)));
    let reading = read(&one_item(item, &with_arxiv));
    assert_eq!(
        pair_states(&reading, 0, 0)[2],
        ("arxiv", PairState::Researched)
    );
}

#[test]
fn a_brief_naming_no_profiles_skips_every_profile_but_web() {
    let mut files = one_item("- [ ] Q1? — profiles: web, openalex", &[]);
    files[1].1 = document("kind: brief");

    let reading = read(&files);

    assert_eq!(
        pair_states(&reading, 0, 0),
        [
            ("web", PairState::Outstanding),
            ("openalex", PairState::Skipped)
        ]
    );
}

#[test]
fn a_question_asked_in_two_rounds_is_one_focus_area_researched_in_both() {
    let mut files = one_item("- [x] Q1? — profiles: web", &[]);
    files[2].1 = outline(
        "## Round 1\n- [x] Q1? — profiles: web\n\
         ## Round 3\n- [ ] Q1? — profiles: web, openalex\n",
    );
    files.push(("findings/01-q1-web.md", finding("Q1?", "web", 1)));

    let reading = read(&files);

    assert_eq!(reading.focus_areas.len(), 1);
    assert_eq!(reading.focus_areas[0].rounds, [1, 3]);
    assert_eq!(
        pair_states(&reading, 0, 0),
        [("web", PairState::Researched)]
    );
    assert_eq!(
        pair_states(&reading, 1, 0),
        [
            ("web", PairState::Researched),
            ("openalex", PairState::Outstanding)
        ]
    );
}

#[test]
fn each_item_lists_its_pairs_in_its_own_written_order() {
    let mut files = one_item("- [ ] Q1?", &[]);
    files[2].1 = outline(
        "## Round 1\n- [x] Q1? — profiles: web, openalex\n\
         ## Round 3\n- [ ] Q1? — profiles: openalex, web\n",
    );

    let reading = read(&files);

    let profiles = |round: usize| -> Vec<&str> {
        reading.rounds[round].items[0]
            .pairs
            .iter()
            .map(|pair| pair.profile.as_str())
            .collect()
    };
    assert_eq!(profiles(0), ["web", "openalex"]);
    assert_eq!(profiles(1), ["openalex", "web"]);
}

fn findings_without_an_outline() -> Vec<(&'static str, String)> {
    vec![
        (ROOT, manifest("researching", "brief.md", 1)),
        ("brief.md", brief("web")),
        ("findings/01-q1-web.md", finding("Q1?", "web", 1)),
        ("findings/02-q2-web.md", finding("Q2?", "web", 1)),
    ]
}

#[test]
fn a_set_without_an_outline_leaves_every_finding_unmatched() {
    let reading = read(&findings_without_an_outline());

    assert_eq!(reading.outline, None);
    assert!(reading.focus_areas.is_empty());
    assert_eq!(
        unmatched_paths(&reading),
        ["findings/01-q1-web.md", "findings/02-q2-web.md"]
    );
}

#[test]
fn an_unreadable_outline_is_marked_and_leaves_every_finding_unmatched() {
    let mut files = findings_without_an_outline();
    files.push(("outline.md", outline("## Round 1\n- [ ] Q1?\n")));

    let reading = read_with(&files, OutlineText::Unreadable);

    assert_eq!(
        reading.outline,
        Some(OutlineStanding::Recognised {
            path: "outline.md".to_owned(),
            readable: false,
        })
    );
    assert!(reading.rounds.is_empty());
    assert_eq!(reading.unmatched_findings.len(), 2);
}

#[test]
fn an_unrecognised_outline_is_marked_with_its_reason_and_leaves_every_finding_unmatched(
) {
    let mut files = findings_without_an_outline();
    files.push((
        "outline.md",
        "Rounds.\n\n## Round 1\n- [ ] Q1?\n".to_owned(),
    ));

    let reading = read(&files);

    assert_eq!(
        reading.outline,
        Some(OutlineStanding::Unrecognised(UnreadDocument {
            document: RoundDocument::Outline,
            path: "outline.md".to_owned(),
            reason: UnrecognisedReason::NoKind,
            remedy: DocumentRemedy::AddKind,
        }))
    );
    assert!(reading.rounds.is_empty());
    assert_eq!(reading.unmatched_findings.len(), 2);
}

#[test]
fn an_unrecognised_brief_is_marked_and_lists_only_web() {
    let mut files = one_item("- [ ] Q1? — profiles: web, openalex", &[]);
    files[1].1 = document("kind: report\nsource_profiles: [web, openalex]");

    let reading = read(&files);

    assert_eq!(
        reading.brief,
        Some(BriefStanding::Unrecognised(UnreadDocument {
            document: RoundDocument::Brief,
            path: "brief.md".to_owned(),
            reason: UnrecognisedReason::Misplaced {
                kind: TopicMemberKind::Report,
                directory: None,
            },
            remedy: DocumentRemedy::SetKind,
        }))
    );
    assert_eq!(
        pair_states(&reading, 0, 0),
        [
            ("web", PairState::Outstanding),
            ("openalex", PairState::Skipped)
        ]
    );
}

fn well_placed() -> Vec<(&'static str, String)> {
    vec![
        (ROOT, manifest("researching", "brief.md", 1)),
        ("brief.md", brief("web, openalex")),
        (
            "outline.md",
            outline("## Round 1\n- [ ] A? — profiles: web, openalex\n"),
        ),
        ("synthesis.md", covering("synthesis", 1, "")),
        ("findings/01-a-web.md", finding("A?", "web", 1)),
        (
            "findings/01-a-web.levels/1.md",
            document("kind: level-note\nquestion: A?"),
        ),
        (
            "reports/scope.md",
            covering("report", 1, "question: Scope?"),
        ),
    ]
}

#[test]
fn the_nine_unrecognised_members_each_carry_their_reason() {
    let mut files = well_placed();
    files.extend([
        (
            "findings/02-bad-web.md",
            "---\nkind: finding\n\nNever closed.\n".to_owned(),
        ),
        ("findings/m.md", document("kind: manifest")),
        ("findings/03-b-web.md", document("kind: bogus")),
        ("findings/04-c-web.md", document("question: C?")),
        ("findings/05-d-web.md", "No frontmatter.\n".to_owned()),
        ("reports/06-e-web.md", finding("E?", "web", 1)),
        ("findings/n.md", document("kind: level-note")),
        ("reports/cost.MD", covering("report", 1, "question: Cost?")),
        (
            "findings/09-gone-web.levels/1.md",
            document("kind: level-note\nquestion: Gone?"),
        ),
    ]);

    let reading = read(&files);

    let unrecognised = |path: &str, reason| UnrecognisedMemberReading {
        path: path.to_owned(),
        reason,
        remedy: None,
    };
    assert_eq!(
        reading.unrecognised_members,
        [
            unrecognised(
                "findings/02-bad-web.md",
                UnrecognisedReason::Unparseable
            ),
            unrecognised(
                "findings/03-b-web.md",
                UnrecognisedReason::NotAMemberKind {
                    kind: "bogus".to_owned()
                }
            ),
            unrecognised("findings/04-c-web.md", UnrecognisedReason::NoKind),
            unrecognised("findings/05-d-web.md", UnrecognisedReason::NoKind),
            unrecognised(
                "findings/09-gone-web.levels/1.md",
                UnrecognisedReason::Orphaned {
                    finding_path: "findings/09-gone-web.md".to_owned()
                }
            ),
            unrecognised(
                "findings/m.md",
                UnrecognisedReason::NotAMemberKind {
                    kind: "manifest".to_owned()
                }
            ),
            unrecognised(
                "findings/n.md",
                UnrecognisedReason::Misnamed {
                    kind: TopicMemberKind::LevelNote
                }
            ),
            unrecognised(
                "reports/06-e-web.md",
                UnrecognisedReason::Misplaced {
                    kind: TopicMemberKind::Finding,
                    directory: Some("reports".to_owned()),
                }
            ),
            UnrecognisedMemberReading {
                remedy: Some(NameRemedy::RenameTo("cost.md".to_owned())),
                ..unrecognised(
                    "reports/cost.MD",
                    UnrecognisedReason::Misnamed {
                        kind: TopicMemberKind::Report,
                    },
                )
            },
        ]
    );
}

#[test]
fn a_misnamed_extension_whose_lower_case_name_is_taken_is_merged() {
    let mut files = well_placed();
    files.extend([
        ("reports/cost.MD", covering("report", 1, "question: Cost?")),
        ("reports/cost.md", covering("report", 1, "question: Cost?")),
    ]);

    let reading = read(&files);

    let remedies: Vec<_> = reading
        .unrecognised_members
        .iter()
        .map(|member| (member.path.as_str(), member.remedy.clone()))
        .collect();
    assert_eq!(
        remedies,
        [(
            "reports/cost.MD",
            Some(NameRemedy::RemoveOrMergeInto("cost.md".to_owned()))
        )]
    );
}

#[test]
fn an_upper_case_extension_finding_leaves_the_pair_it_would_answer_outstanding()
{
    let mut files = well_placed();
    files.push(("findings/01-a-openalex.MD", finding("A?", "openalex", 1)));

    let reading = read(&files);

    assert_eq!(
        pair_states(&reading, 0, 0),
        [
            ("web", PairState::Researched),
            ("openalex", PairState::Outstanding)
        ]
    );
}

fn level_note(question: &str, extra: &str) -> String {
    document(&format!("kind: level-note\nquestion: {question}\n{extra}"))
}

#[test]
fn level_notes_are_listed_in_lineage_order() {
    let mut files = well_placed();
    files.retain(|(path, _)| !path.contains(".levels/"));
    for lineage in ["3-2-1", "2-2", "1", "3-1-1", "2-1"] {
        files.push((
            Box::leak(
                format!("findings/01-a-web.levels/{lineage}.md")
                    .into_boxed_str(),
            ),
            level_note("A?", ""),
        ));
    }

    let reading = read(&files);

    let lineages: Vec<String> = reading.focus_areas[0].findings[0]
        .finding
        .level_notes
        .iter()
        .map(|note| note.lineage.to_string())
        .collect();
    assert_eq!(lineages, ["1", "2-1", "2-2", "3-1-1", "3-2-1"]);
}

#[test]
fn a_finding_without_level_notes_lists_none() {
    let mut files = well_placed();
    files.retain(|(path, _)| !path.contains(".levels/"));

    let reading = read(&files);

    assert!(reading.focus_areas[0].findings[0]
        .finding
        .level_notes
        .is_empty());
}

#[test]
fn a_level_note_carries_its_lineage_level_question_and_follow_ups() {
    let mut files = well_placed();
    files.retain(|(path, _)| !path.contains(".levels/"));
    files.extend([
        (
            "findings/01-a-web.levels/1.md",
            level_note("A?", "title: A\nfollow_ups: [\"B?\", \"C?\"]"),
        ),
        (
            "findings/01-a-web.levels/2-1.md",
            level_note("B?", "level: 3\nfollow_ups: B and C"),
        ),
    ]);

    let reading = read(&files);

    let notes = &reading.focus_areas[0].findings[0].finding.level_notes;
    let summary: Vec<(String, u32, Option<&str>, &[String])> = notes
        .iter()
        .map(|note| {
            (
                note.lineage.to_string(),
                note.level.get(),
                note.question.as_deref(),
                note.follow_ups.as_slice(),
            )
        })
        .collect();
    assert_eq!(
        summary,
        [
            (
                "1".to_owned(),
                1,
                Some("A?"),
                &["B?".to_owned(), "C?".to_owned()][..]
            ),
            ("2-1".to_owned(), 3, Some("B?"), &[][..]),
        ]
    );
    assert_eq!(notes[0].path, "findings/01-a-web.levels/1.md");
    assert_eq!(notes[0].title.as_deref(), Some("A"));
    assert_eq!(notes[1].title, None);
    assert_eq!(
        notes[0].level,
        Level::of(
            &research::topic::counts::StoredCount::Missing,
            &Lineage::root()
        )
    );
}

#[test]
fn a_report_carries_its_question_and_coverage() {
    let mut files = well_placed();
    files.extend([
        (
            "reports/answered.md",
            covering("report", 1, "question: Answered?\ncoverage: answered"),
        ),
        (
            "reports/untitled.md",
            covering("report", 1, "coverage: partial"),
        ),
    ]);

    let reading = read(&files);

    let reports: Vec<(&str, Option<&str>, Option<&Coverage>)> = reading
        .reports
        .iter()
        .map(|report| {
            (
                report.path.as_str(),
                report.question.as_deref(),
                report.coverage.as_ref(),
            )
        })
        .collect();
    assert_eq!(
        reports,
        [
            (
                "reports/answered.md",
                Some("Answered?"),
                Some(&Coverage::Answered)
            ),
            ("reports/scope.md", Some("Scope?"), None),
            ("reports/untitled.md", None, Some(&Coverage::Partial)),
        ]
    );
}

#[test]
fn every_member_is_listed_in_path_order_with_its_role_title_day_and_status() {
    let files = vec![
        (
            "synthesis.md",
            document(
                "kind: synthesis\ntitle: Synthesis\n\
                 date: \"2026-05-12T09:30:00+00:00\"\nstatus: complete",
            ),
        ),
        (ROOT, manifest("synthesised", "synthesis.md", 1)),
        ("findings/notes.md", "---\nkind: finding\n".to_owned()),
        (
            "brief.md",
            document("kind: brief\ndate: 2026\nstatus: drafted"),
        ),
    ];

    let reading = read(&files);

    let members: Vec<_> = reading
        .members
        .iter()
        .map(|member| {
            (
                member.path.as_str(),
                member.role.clone(),
                member.title.as_deref(),
                member.day.as_deref(),
                member.status.clone(),
            )
        })
        .collect();
    assert_eq!(
        members,
        [
            (
                "brief.md",
                MemberRole::Recognised(TopicMemberKind::Brief),
                None,
                None,
                Some(MemberStatus::Other("drafted".to_owned())),
            ),
            (
                "findings/notes.md",
                MemberRole::Unrecognised {
                    reason: UnrecognisedReason::Unparseable,
                    remedy: None,
                },
                None,
                None,
                None,
            ),
            (
                ROOT,
                MemberRole::Manifest,
                Some("LLM Agent Planning"),
                None,
                Some(MemberStatus::Lifecycle(SetStatus::Synthesised)),
            ),
            (
                "synthesis.md",
                MemberRole::Recognised(TopicMemberKind::Synthesis),
                Some("Synthesis"),
                Some("2026-05-12"),
                Some(MemberStatus::Lifecycle(SetStatus::Complete)),
            ),
        ]
    );
}

#[test]
fn a_report_or_synthesis_member_carries_its_own_coverage_and_staleness() {
    let mut files = well_placed();
    files.push((
        "reports/answered.md",
        covering(
            "report",
            1,
            "title: Answered\nquestion: Answered?\ncoverage: answered",
        ),
    ));

    let reading = read(&files);

    let facts = |path: &str| {
        reading
            .members
            .iter()
            .find(|member| member.path == path)
            .map(|member| (member.coverage.clone(), member.staleness.clone()))
    };
    let report = &reading.reports[0];
    assert_eq!(report.title.as_deref(), Some("Answered"));
    assert_eq!(
        facts(&report.path),
        Some((Some(Coverage::Answered), report.staleness.clone()))
    );
    let synthesis = reading.synthesis.as_ref();
    assert_eq!(
        synthesis.and_then(|synthesis| facts(&synthesis.path)),
        Some((
            None,
            synthesis.and_then(|synthesis| synthesis.staleness.clone())
        ))
    );
}

#[test]
fn an_item_lists_the_other_rounds_its_question_is_asked_in() {
    let mut files = one_item("- [ ] Q1?", &[]);
    files[2].1 = outline(
        "- [ ] Q1?\n## Round 1\n- [ ] Q1?\n## Round 2\n- [ ] Q2?\n\
         ## Round 3\n- [ ] Q1?\n",
    );

    let reading = read(&files);

    let others: Vec<Vec<Vec<u32>>> = reading
        .rounds
        .iter()
        .map(|round| {
            round
                .items
                .iter()
                .map(|item| item.other_rounds.clone())
                .collect()
        })
        .collect();
    assert_eq!(
        others,
        [vec![vec![1, 3]], vec![vec![3]], vec![vec![]], vec![vec![1]]]
    );
    assert_eq!(reading.rounds[0].number, None);
    assert_eq!(reading.rounds[0].items[0].focus_area, FocusAreaIndex(0));
    assert_eq!(reading.rounds[2].items[0].focus_area, FocusAreaIndex(1));
}

#[test]
fn a_synthesis_md_without_kind_is_no_synthesis_and_is_listed_unrecognised() {
    let mut files = well_placed();
    files[3].1 = document("rounds_covered: 1");

    let reading = read(&files);

    assert_eq!(reading.synthesis, None);
    assert_eq!(
        reading.unrecognised_members,
        [UnrecognisedMemberReading {
            path: "synthesis.md".to_owned(),
            reason: UnrecognisedReason::NoKind,
            remedy: None,
        }]
    );
}

#[test]
fn the_reading_is_titled_by_its_title_rule() {
    let trusted = read(&well_placed());
    assert_eq!(trusted.title, "LLM Agent Planning");

    let mut files = well_placed();
    files[0].1 =
        document("kind: manifest\ntitle: LLM Agent Planning\nstatus: bogus");
    let untrusted = read(&files);
    assert_eq!(untrusted.title, SET_ID);
}

fn untrusted_sets() -> [(Vec<(&'static str, String)>, ManifestFault); 2] {
    let mut unclosed = well_placed();
    "---\nkind: manifest\nstatus: researching\n\nBody.\n"
        .clone_into(&mut unclosed[0].1);
    let mut bad_status = well_placed();
    bad_status[0].1 = document("kind: manifest\nstatus: bogus\nround_count: 3");
    bad_status[3].1 = covering("synthesis", 2, "");
    [
        (unclosed, ManifestFault::Unparseable),
        (
            bad_status,
            ManifestFault::BadStatus(Some("bogus".to_owned())),
        ),
    ]
}

#[test]
fn an_untrusted_manifest_drops_status_and_marks_and_keeps_everything_else() {
    for (mut files, fault) in untrusted_sets() {
        files.push(("findings/02-x-web.md", finding("X?", "web", 1)));
        files.push(("findings/m.md", document("kind: manifest")));

        let reading = read(&files);

        assert_eq!(
            reading.manifest.standing,
            ManifestStanding::Untrusted(fault.clone())
        );
        assert_eq!(
            reading.synthesis.as_ref().map(|s| s.staleness.clone()),
            Some(None),
            "{fault:?}"
        );
        assert!(reading
            .reports
            .iter()
            .all(|report| report.staleness.is_none()));
        assert_eq!(reading.rounds.len(), 1, "{fault:?}");
        assert_eq!(reading.focus_areas.len(), 1, "{fault:?}");
        assert_eq!(
            pair_states(&reading, 0, 0),
            [
                ("web", PairState::Researched),
                ("openalex", PairState::Outstanding)
            ]
        );
        assert_eq!(unmatched_paths(&reading), ["findings/02-x-web.md"]);
        assert_eq!(reading.unrecognised_members.len(), 1, "{fault:?}");
        assert!(
            reading.members.iter().all(|member| member.status.is_none()),
            "{fault:?}"
        );
        assert_eq!(
            reading.focus_areas[0].findings[0].finding.level_notes.len(),
            1
        );
    }
}

#[test]
fn an_unmatched_finding_carries_its_depth_and_level_notes() {
    let mut files = well_placed();
    files[2].1 = outline("## Round 1\n- [ ] Other?\n");
    files[4].1 = document(
        "kind: finding\nquestion: A?\nsource_profile: web\nround: 1\ndepth: 2",
    );

    let reading = read(&files);

    let unmatched = &reading.unmatched_findings[0].finding;
    assert_eq!(unmatched.depth, Depth::new(2).unwrap_or_default());
    assert_eq!(unmatched.level_notes.len(), 1);
}

#[test]
fn the_reading_carries_the_outline_s_round_lines() {
    let reading = read(&well_placed());

    assert_eq!(reading.round_lines, Some(7..=8));
}

#[test]
fn the_manifest_reading_names_the_root_path() {
    let reading = read(&well_placed());

    assert_eq!(reading.manifest.path, ROOT);
}

#[test]
fn a_trusted_set_without_a_synthesis_has_none() {
    let mut files = well_placed();
    files.retain(|(path, _)| *path != "synthesis.md");

    assert_eq!(read(&files).synthesis, None);
}

#[test]
fn a_finding_with_an_unreadable_round_has_none_and_reads_last() {
    let reading = read(&one_item(
        "- [ ] Q1? — profiles: web",
        &[
            (
                "findings/01-q1-web.md",
                document(
                    "kind: finding\nquestion: Q1?\n\
                     source_profile: web\nround: soon",
                ),
            ),
            ("findings/02-q1-web.md", finding("Q1?", "web", 2)),
        ],
    ));

    assert_eq!(
        area_paths(&reading, 0),
        ["findings/02-q1-web.md", "findings/01-q1-web.md"]
    );
    assert_eq!(reading.focus_areas[0].findings[1].finding.round, None);
    assert_eq!(
        reading.rounds[0].items[0].pairs[0].finding_paths,
        ["findings/02-q1-web.md", "findings/01-q1-web.md"]
    );
}

#[test]
fn unmatched_findings_and_reports_are_listed_by_path() {
    let reading = read(&[
        (ROOT, manifest("researching", "brief.md", 1)),
        ("reports/b.md", covering("report", 1, "")),
        ("reports/a.md", covering("report", 1, "")),
        ("findings/02-b-web.md", finding("B?", "web", 1)),
        ("findings/01-a-web.md", finding("A?", "web", 2)),
    ]);

    assert_eq!(
        unmatched_paths(&reading),
        ["findings/01-a-web.md", "findings/02-b-web.md"]
    );
    let reports: Vec<&str> = reading
        .reports
        .iter()
        .map(|report| report.path.as_str())
        .collect();
    assert_eq!(reports, ["reports/a.md", "reports/b.md"]);
}

#[test]
fn findings_carry_their_profile_and_depth_and_unmatched_findings_their_question_and_profile(
) {
    let reading = read(&one_item(
        "- [ ] Q1? — profiles: web",
        &[
            (
                "findings/01-q1-web.md",
                document(
                    "kind: finding\nquestion: Q1?\n\
                     source_profile: web\nround: 1\ndepth: 3",
                ),
            ),
            ("findings/02-q9-arxiv.md", finding("Q9?", "arxiv", 1)),
        ],
    ));

    let placed = &reading.focus_areas[0].findings[0].finding;
    assert_eq!(placed.profile.as_deref(), Some("web"));
    assert_eq!(placed.depth.levels(), 3);
    assert_eq!(placed.round, Some(1));
    let unmatched = &reading.unmatched_findings[0];
    assert_eq!(unmatched.question.as_deref(), Some("Q9?"));
    assert_eq!(unmatched.finding.profile.as_deref(), Some("arxiv"));
    assert_eq!(unmatched.finding.depth, Depth::default());
    assert_eq!(
        paths(std::slice::from_ref(&unmatched.finding)),
        ["findings/02-q9-arxiv.md"]
    );
}

#[test]
fn the_reading_opens_on_the_member_its_opening_rule_gives() {
    assert_eq!(
        read(&criterion_one()).opening_member.as_deref(),
        Some("synthesis.md")
    );
    let [(unclosed, _), _] = untrusted_sets();
    assert_eq!(read(&unclosed).opening_member.as_deref(), Some("brief.md"));
}

#[test]
fn the_reading_counts_every_recognised_finding_matched_and_unmatched() {
    let mut files = well_placed();
    files.extend([
        ("findings/02-x-web.md", finding("X?", "web", 1)),
        ("findings/03-a-openalex.MD", finding("A?", "openalex", 1)),
    ]);

    let reading = read(&files);

    assert_eq!(reading.finding_count, 2);
}

#[test]
fn the_reading_says_whether_the_outline_is_present_not_yet_written_or_missing()
{
    let without_outline = findings_without_an_outline();
    let mut briefed = without_outline.clone();
    briefed.retain(|(path, _)| !path.starts_with("findings/"));

    assert_eq!(
        read(&well_placed()).outline_presence,
        OutlinePresence::Present
    );
    assert_eq!(
        read(&briefed).outline_presence,
        OutlinePresence::NotYetOutlined
    );
    assert_eq!(
        read(&without_outline).outline_presence,
        OutlinePresence::MissingBesideFindings
    );
}
