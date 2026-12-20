#![allow(clippy::too_many_lines)]

mod support;

use corpus::set::page::Block;
use corpus::set::page::Bodies;
use corpus::set::page::BodyRead;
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
use corpus::set::page::TieredSource;
use corpus::set::page::Tone;
use corpus::set::page::UnreadLines;
use corpus::set::page::WebAddress;
use research::topic::reading::outline_presence::OutlinePresence;
use research::topic::round_documents::OutlineText;
use research_views::member_sources::MemberSources;
use research_views::topic_page::topic_page;
use support::at_path;
use support::bodies_of;
use support::chip;
use support::document;
use support::emphasis;
use support::empty_note;
use support::entries;
use support::labelled;
use support::mark;
use support::member;
use support::muted;
use support::page_of;
use support::plain;
use support::presentation;
use support::reading_with;
use support::section;
use support::snapshot;
use support::split;
use support::Files;
use support::ROOT;

const SET_ID: &str = "llm-agent-planning";
const PLAN_WEB: &str = "findings/01-how-do-agents-plan-web.md";
const PLAN_OPENALEX: &str = "findings/01-how-do-agents-plan-openalex.md";
const TOOLS_WEB: &str = "findings/02-which-tools-web.md";
const REPORT: &str = "reports/how-do-agents-plan.md";

fn manifest(status: &str, primary: &str, round_count: u32) -> String {
    document(&format!(
        "kind: manifest\ntitle: LLM agent planning\nstatus: {status}\n\
         primary: {primary}\nround_count: {round_count}"
    ))
}

fn finding(question: &str, profile: &str, round: u32) -> String {
    document(&format!(
        "kind: finding\nquestion: \"{question}\"\n\
         source_profile: {profile}\nround: {round}"
    ))
}

fn criterion_one() -> Files {
    vec![
        (ROOT, manifest("researching", "synthesis.md", 2)),
        (
            "brief.md",
            document("kind: brief\nsource_profiles: [web, openalex]"),
        ),
        (
            "outline.md",
            "---\nkind: outline\n---\n\n## Round 1\n\
             - [x] How do agents plan? — profiles: web, openalex\n\
             - [ ] How do agents recover? — profiles: web, openalex\n"
                .to_owned(),
        ),
        (
            PLAN_WEB,
            document(
                "kind: finding\nquestion: How do agents plan?\n\
                 source_profile: web\nround: 1\ndepth: 2",
            ),
        ),
        (PLAN_OPENALEX, finding("How do agents plan?", "openalex", 1)),
        (TOOLS_WEB, finding("Which tools?", "web", 1)),
        (
            "synthesis.md",
            document("kind: synthesis\nrounds_covered: 1"),
        ),
        (
            REPORT,
            document(
                "kind: report\nquestion: How do agents plan?\n\
                 coverage: answered\nrounds_covered: 1",
            ),
        ),
    ]
}

fn finding_entry(path: &str, tokens: Vec<corpus::set::page::Token>) -> Entry {
    Entry {
        tokens,
        reveal: Reveal::WhileOpen,
        ..Entry::link(path)
    }
}

fn stale_behind(covered: u32, of: u32) -> corpus::set::page::Mark {
    split(
        Tone::Amber,
        "stale",
        &format!("covers {covered} of {of} rounds"),
    )
}

#[test]
fn criterion_one_lays_out_as_the_reference_design() {
    let page = page_of(SET_ID, &criterion_one());

    let researched = |profile, href| {
        chip(Tone::Accent, Pip::Filled, profile, "researched", Some(href))
    };
    let outstanding = |profile| {
        chip(Tone::Neutral, Pip::Hollow, profile, "outstanding", None)
    };
    let reopened_note = plain("may be out of date: the set has been reopened");
    assert_eq!(
        page,
        SetPageDocument {
            header: PageHeader {
                title: "LLM agent planning".to_owned(),
                marks: vec![
                    mark(Tone::Stage(Stage::Third), "Researching"),
                    mark(Tone::Strong, "reopened"),
                ],
                meta: Some(plain("2 rounds · 3 findings")),
            },
            banner: None,
            default_member: Some("synthesis.md".to_owned()),
            sections: vec![
                Section {
                    title: "Set".to_owned(),
                    count: None,
                    note: None,
                    empty: None,
                    content: SectionContent::Entries(vec![
                        labelled("Manifest", ROOT),
                        labelled("Brief", "brief.md"),
                        labelled("Outline", "outline.md"),
                        Entry {
                            marks: vec![stale_behind(1, 2)],
                            ..labelled("Synthesis", "synthesis.md")
                        },
                    ]),
                },
                Section {
                    title: "Findings".to_owned(),
                    count: Some(3),
                    note: None,
                    empty: None,
                    content: SectionContent::Groups(vec![
                        Group {
                            tag: Some("Q1".to_owned()),
                            heading: "How do agents plan?".to_owned(),
                            subheading: Some("round 1".to_owned()),
                            empty: None,
                            entries: vec![
                                finding_entry(
                                    PLAN_OPENALEX,
                                    vec![
                                        emphasis("openalex"),
                                        muted("depth 1"),
                                        muted("round 1"),
                                    ],
                                ),
                                finding_entry(
                                    PLAN_WEB,
                                    vec![
                                        emphasis("web"),
                                        muted("depth 2"),
                                        muted("round 1"),
                                    ],
                                ),
                            ],
                        },
                        Group {
                            tag: Some("Q2".to_owned()),
                            heading: "How do agents recover?".to_owned(),
                            subheading: Some("round 1".to_owned()),
                            empty: Some(plain("not yet researched")),
                            entries: vec![],
                        },
                    ]),
                },
                Section {
                    title: "Unmatched findings".to_owned(),
                    count: Some(1),
                    note: Some(plain("question not in the outline")),
                    empty: None,
                    content: SectionContent::Entries(vec![Entry {
                        label: Some(plain("Which tools?")),
                        ..finding_entry(
                            TOOLS_WEB,
                            vec![
                                emphasis("web"),
                                muted("depth 1"),
                                muted("round 1"),
                            ],
                        )
                    }]),
                },
                Section {
                    title: "Reports".to_owned(),
                    count: Some(1),
                    note: None,
                    empty: None,
                    content: SectionContent::Entries(vec![Entry {
                        label: Some(plain("How do agents plan?")),
                        marks: vec![
                            mark(Tone::Green, "answered"),
                            stale_behind(1, 2),
                        ],
                        notes: vec![reopened_note.clone()],
                        ..Entry::link(REPORT)
                    }]),
                },
            ],
            members: vec![
                presentation(
                    "brief.md",
                    "brief.md",
                    vec![mark(Tone::Neutral, "brief")]
                ),
                presentation(
                    PLAN_OPENALEX,
                    "01-how-do-agents-plan-openalex.md",
                    vec![mark(Tone::Neutral, "finding")]
                ),
                presentation(
                    PLAN_WEB,
                    "01-how-do-agents-plan-web.md",
                    vec![mark(Tone::Neutral, "finding")]
                ),
                presentation(
                    TOOLS_WEB,
                    "02-which-tools-web.md",
                    vec![mark(Tone::Neutral, "finding")]
                ),
                presentation(
                    ROOT,
                    "LLM agent planning",
                    vec![
                        mark(Tone::Neutral, "manifest"),
                        mark(Tone::Stage(Stage::Third), "Researching"),
                    ]
                ),
                MemberPresentation {
                    body: MemberBody {
                        replacements: vec![Replacement {
                            first_line: 5,
                            last_line: 7,
                            block: Block::Checklist(Checklist {
                                summary: Some(plain(
                                    "1 round · 2 outline items · \
                                     2 of 4 pairs researched"
                                )),
                                groups: vec![ChecklistGroup {
                                    heading: Some("Round 1".to_owned()),
                                    items: vec![
                                        ChecklistItem {
                                            checked: true,
                                            tag: Some("Q1".to_owned()),
                                            text: plain("How do agents plan?"),
                                            meta: vec![],
                                            chips: vec![
                                                researched("web", PLAN_WEB),
                                                researched(
                                                    "openalex",
                                                    PLAN_OPENALEX
                                                ),
                                            ],
                                        },
                                        ChecklistItem {
                                            checked: false,
                                            tag: Some("Q2".to_owned()),
                                            text: plain(
                                                "How do agents recover?"
                                            ),
                                            meta: vec![],
                                            chips: vec![
                                                outstanding("web"),
                                                outstanding("openalex"),
                                            ],
                                        },
                                    ],
                                }],
                            }),
                        }],
                        unreadable: None,
                    },
                    ..presentation(
                        "outline.md",
                        "outline.md",
                        vec![mark(Tone::Neutral, "outline")],
                    )
                },
                MemberPresentation {
                    notes: vec![reopened_note],
                    ..presentation(
                        REPORT,
                        "how-do-agents-plan.md",
                        vec![
                            mark(Tone::Neutral, "report"),
                            mark(Tone::Green, "answered"),
                            stale_behind(1, 2),
                        ],
                    )
                },
                presentation(
                    "synthesis.md",
                    "synthesis.md",
                    vec![mark(Tone::Neutral, "synthesis"), stale_behind(1, 2)]
                ),
            ],
        }
    );
}

fn untrusted(manifest_text: &str) -> Files {
    let mut files = criterion_one();
    manifest_text.clone_into(&mut files[0].1);
    files
}

#[test]
fn an_untrusted_manifest_shows_the_banner_and_no_status_or_marks() {
    let unclosed = "---\nkind: manifest\nstatus: researching\n\nBody.\n";
    let bad_status = document(
        "kind: manifest\nstatus: bogus\nround_count: 3\nprimary: synthesis.md",
    );
    let no_status = document("kind: manifest\nround_count: 3");
    for (manifest_text, body) in [
        (
            unclosed.to_owned(),
            "manifest.md has frontmatter that could not be parsed, so this \
             set has no status. Every member is still listed.",
        ),
        (
            bad_status,
            "manifest.md has status \u{201c}bogus\u{201d}, which is not a \
             set status, so this set has no status. Every member is still \
             listed.",
        ),
        (
            no_status,
            "manifest.md names no status, so this set has no status. Every \
             member is still listed.",
        ),
    ] {
        let page = page_of(SET_ID, &untrusted(&manifest_text));

        assert_eq!(
            page.header,
            PageHeader {
                title: SET_ID.to_owned(),
                marks: vec![mark(Tone::Red, "set error in manifest.md")],
                meta: None,
            }
        );
        assert_eq!(
            page.banner,
            Some(Notice {
                tone: NoticeTone::Error,
                title: Some("Set manifest unreadable".to_owned()),
                body: plain(body),
                link: Some(Link {
                    href: ROOT.to_owned(),
                    text: "Open manifest.md".to_owned(),
                }),
            })
        );
        assert_eq!(page.default_member.as_deref(), Some("brief.md"));
        let every_mark =
            page.members.iter().flat_map(|member| &member.marks).chain(
                entries(section(&page, "Set"))
                    .iter()
                    .chain(entries(section(&page, "Reports")))
                    .flat_map(|entry| &entry.marks),
            );
        for mark in every_mark {
            assert!(
                !matches!(mark.tone, Tone::Stage(_) | Tone::Strong)
                    && mark.text != "stale",
                "{mark:?}"
            );
        }
        assert!(entries(section(&page, "Reports"))
            .iter()
            .all(|report| report.notes.is_empty()));
        assert_eq!(
            entries(section(&page, "Unmatched findings")).len(),
            1,
            "the rest of the page is still derived"
        );
    }
}

fn well_placed() -> Files {
    vec![
        (ROOT, manifest("researching", "brief.md", 1)),
        ("brief.md", document("kind: brief\nsource_profiles: [web]")),
        (
            "outline.md",
            "---\nkind: outline\n---\n\n## Round 1\n- [ ] A? — profiles: web\n"
                .to_owned(),
        ),
        (
            "synthesis.md",
            document("kind: synthesis\nrounds_covered: 1"),
        ),
        ("findings/01-a-web.md", finding("A?", "web", 1)),
        (
            "findings/01-a-web.levels/1.md",
            document("kind: level-note\nquestion: A?"),
        ),
        (
            "reports/scope.md",
            document("kind: report\nquestion: Scope?\nrounds_covered: 1"),
        ),
    ]
}

#[test]
fn the_nine_unrecognised_members_show_their_reasons() {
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
        ("reports/cost.MD", document("kind: report\nquestion: Cost?")),
        (
            "findings/09-gone-web.levels/1.md",
            document("kind: level-note\nquestion: Gone?"),
        ),
    ]);

    let page = page_of(SET_ID, &files);

    let listed = |path: &str, reason: &str| Entry {
        path: Some(path.to_owned()),
        notes: vec![plain(reason)],
        ..Entry::link(path)
    };
    assert_eq!(
        section(&page, "Unrecognised documents"),
        Some(&Section {
            title: "Unrecognised documents".to_owned(),
            count: Some(9),
            note: None,
            empty: None,
            content: SectionContent::Entries(vec![
                listed(
                    "findings/02-bad-web.md",
                    "frontmatter could not be parsed"
                ),
                listed(
                    "findings/03-b-web.md",
                    "kind \u{201c}bogus\u{201d} is not a member kind"
                ),
                listed("findings/04-c-web.md", "no kind declared"),
                listed("findings/05-d-web.md", "no kind declared"),
                listed(
                    "findings/09-gone-web.levels/1.md",
                    "no recognised finding at findings/09-gone-web.md"
                ),
                listed(
                    "findings/m.md",
                    "kind \u{201c}manifest\u{201d} is not a member kind"
                ),
                listed(
                    "findings/n.md",
                    "name not accepted for a level note: expected \
                     <finding>.levels/<lineage>.md"
                ),
                listed("reports/06-e-web.md", "a finding belongs in findings/"),
                listed(
                    "reports/cost.MD",
                    "extension in the wrong case; rename it to cost.md"
                ),
            ]),
        })
    );
    assert_eq!(
        member(&page, "reports/06-e-web.md").map(|member| member.marks.clone()),
        Some(vec![split(
            Tone::Red,
            "unrecognised",
            "a finding belongs in findings/"
        )])
    );
    for well_placed in [
        "brief.md",
        "outline.md",
        "synthesis.md",
        "findings/01-a-web.md",
        "findings/01-a-web.levels/1.md",
        "reports/scope.md",
    ] {
        assert!(
            member(&page, well_placed).is_some_and(|member| member
                .marks
                .iter()
                .all(|mark| mark.text != "unrecognised")),
            "{well_placed}"
        );
    }
}

#[test]
fn an_unrecognised_brief_and_outline_show_their_notes() {
    let mut files = criterion_one();
    files[1].1 = document("kind: report\nsource_profiles: [web, openalex]");
    files[2].1 = files[2].1.replace("kind: outline\n", "");

    let page = page_of(SET_ID, &files);

    let set = entries(section(&page, "Set"));
    assert_eq!(
        set[1],
        Entry::note(vec![at_path(
            "brief.md",
            " is not read (it has kind 'report'; set 'kind' to 'brief'), so \
             only web is researched"
        )])
    );
    assert_eq!(
        set[2],
        Entry::note(vec![at_path(
            "outline.md",
            " is not read (it names no kind; add 'kind: outline' to its \
             frontmatter), so no finding can be matched to a question"
        )])
    );
}

#[test]
fn an_unrecognised_brief_whose_exact_name_is_taken_shows_the_remove_or_merge_remedy(
) {
    let mut files = criterion_one();
    files[1].1 = document("kind: report");
    files.push(("brief.MD", document("kind: brief")));

    let page = page_of(SET_ID, &files);

    assert_eq!(
        entries(section(&page, "Set"))[1],
        Entry::note(vec![at_path(
            "brief.MD",
            " is not read (it is not named exactly brief.md; remove it or \
             merge it into brief.md), so only web is researched"
        )])
    );
}

fn unreadable_outline_page() -> SetPageDocument {
    let files = criterion_one();
    topic_page(
        &reading_with(SET_ID, &files, OutlineText::Unreadable),
        &MemberSources::read_from(
            &snapshot(SET_ID, &files),
            &bodies_of(&files),
        ),
    )
}

#[test]
fn an_unreadable_outline_shows_its_notice() {
    let page = unreadable_outline_page();

    let unreadable = at_path(
        "outline.md",
        " could not be read, so no finding can be matched to a question",
    );
    let set = entries(section(&page, "Set"));
    assert_eq!(set[2], labelled("Outline", "outline.md"));
    assert_eq!(set[3], Entry::note(vec![unreadable.clone()]));
    assert_eq!(
        member(&page, "outline.md").map(|outline| &outline.body),
        Some(&MemberBody {
            replacements: vec![],
            unreadable: Some(Notice {
                tone: NoticeTone::Neutral,
                title: None,
                body: unreadable,
                link: None,
            }),
        })
    );
    assert_eq!(entries(section(&page, "Unmatched findings")).len(), 3);
}

#[test]
fn an_unreadable_outline_s_notice_has_no_title() {
    let page = unreadable_outline_page();

    let notice = member(&page, "outline.md")
        .and_then(|outline| outline.body.unreadable.as_ref());
    assert_eq!(notice.map(|notice| notice.title.clone()), Some(None));
}

#[test]
fn a_readable_outline_replaces_its_round_lines_with_a_checklist() {
    let mut files = criterion_one();
    files[2].1 = "---\nkind: outline\n---\n\n# Outline\n\nProse.\n\n\
                  - [ ] Lead?\n## Round 1\n- [x] How do agents plan?\n\
                  ## Round 2\n\n## Notes\n\nMore.\n"
        .to_owned();

    let page = page_of(SET_ID, &files);

    let replacement = member(&page, "outline.md")
        .and_then(|outline| outline.body.replacements.first());
    assert_eq!(
        replacement.map(|r| (r.first_line, r.last_line)),
        Some((9, 12))
    );
    let checklist = replacement.and_then(|r| checklist_of(&r.block));
    let headings: Vec<Option<&str>> = checklist
        .iter()
        .flat_map(|checklist| &checklist.groups)
        .map(|group| group.heading.as_deref())
        .collect();
    assert_eq!(headings, [None, Some("Round 1"), Some("Round 2")]);
    assert_eq!(
        checklist.and_then(|checklist| checklist.summary.clone()),
        Some(plain(
            "2 rounds · 2 outline items · 1 of 2 pairs researched"
        ))
    );
}

#[test]
fn level_notes_are_revealed_while_their_finding_is_open() {
    let mut files = well_placed();
    files.push((
        "findings/01-a-web.levels/2-1.md",
        document("kind: level-note\nquestion: B?\nfollow_ups: [\"C?\"]"),
    ));

    let page = page_of(SET_ID, &files);

    let groups = groups(&page);
    let finding = &groups[0].entries[0];
    assert_eq!(finding.reveal, Reveal::WhileOpen);
    assert_eq!(
        finding.children,
        [
            Entry {
                label: Some(plain("A?")),
                tag: Some("1".to_owned()),
                tokens: vec![muted("level 1")],
                notes: vec![plain("no follow-ups")],
                ..Entry::link("findings/01-a-web.levels/1.md")
            },
            Entry {
                label: Some(plain("B?")),
                tag: Some("2-1".to_owned()),
                tokens: vec![muted("level 2")],
                details: Some(Details {
                    heading: "follow-ups".to_owned(),
                    items: vec![plain("C?")],
                }),
                ..Entry::link("findings/01-a-web.levels/2-1.md")
            },
        ]
    );
}

fn level_note_label(note: String) -> Option<corpus::set::page::Text> {
    let mut files = well_placed();
    files[5].1 = note;
    let page = page_of(SET_ID, &files);
    groups(&page)
        .first()?
        .entries
        .first()?
        .children
        .first()?
        .label
        .clone()
}

#[test]
fn a_level_note_is_labelled_by_its_question() {
    assert_eq!(
        level_note_label(document(
            "kind: level-note\nquestion: A?\ntitle: Root"
        )),
        Some(plain("A?"))
    );
}

#[test]
fn a_level_note_without_a_question_is_labelled_by_its_title() {
    assert_eq!(
        level_note_label(document("kind: level-note\ntitle: Root note")),
        Some(plain("Root note"))
    );
}

#[test]
fn a_level_note_without_a_question_or_title_is_labelled_by_its_file_name() {
    assert_eq!(
        level_note_label(document("kind: level-note")),
        Some(plain("1.md"))
    );
}

#[test]
fn a_report_covering_every_round_of_a_reopened_set_shows_no_stale_mark() {
    let mut files = criterion_one();
    files[7].1 = document(
        "kind: report\nquestion: How do agents plan?\ncoverage: answered\n\
         rounds_covered: 2",
    );

    let page = page_of(SET_ID, &files);

    let report = &entries(section(&page, "Reports"))[0];
    assert_eq!(report.marks, [mark(Tone::Green, "answered")]);
    assert_eq!(
        report.notes,
        [plain("may be out of date: the set has been reopened")]
    );
}

#[test]
fn each_stale_cause_has_its_detail() {
    let mut files = criterion_one();
    files[6].1 = document("kind: synthesis\nrounds_covered: 2");

    let page = page_of(SET_ID, &files);

    assert_eq!(
        entries(section(&page, "Set"))[3].marks,
        [split(Tone::Amber, "stale", "written before reopening")]
    );
}

#[test]
fn a_stale_document_shows_one_mark_detailed_by_its_first_cause() {
    let page = page_of(SET_ID, &criterion_one());

    assert_eq!(
        member(&page, "synthesis.md").map(|synthesis| synthesis.marks.clone()),
        Some(vec![mark(Tone::Neutral, "synthesis"), stale_behind(1, 2)])
    );
}

const fn checklist_of(block: &Block) -> Option<&Checklist> {
    match block {
        Block::Checklist(checklist) => Some(checklist),
        Block::Sources(_) => None,
    }
}

fn checklist_items(page: &SetPageDocument) -> Vec<ChecklistItem> {
    member(page, "outline.md")
        .and_then(|outline| {
            outline
                .body
                .replacements
                .iter()
                .find_map(|replacement| checklist_of(&replacement.block))
        })
        .map(|checklist| {
            checklist
                .groups
                .iter()
                .flat_map(|group| group.items.clone())
                .collect()
        })
        .unwrap_or_default()
}

#[test]
fn a_skipped_pair_shows_a_quiet_chip_with_a_faded_pip() {
    let mut files = criterion_one();
    files[1].1 = document("kind: brief\nsource_profiles: [web]");

    let page = page_of(SET_ID, &files);

    assert_eq!(
        checklist_items(&page)[1].chips,
        [
            chip(Tone::Neutral, Pip::Hollow, "web", "outstanding", None),
            chip(Tone::Quiet, Pip::Faded, "openalex", "skipped", None),
        ]
    );
}

#[test]
fn an_item_asked_in_two_rounds_notes_the_other_round() {
    let mut files = criterion_one();
    files[2].1 = "---\nkind: outline\n---\n\n## Round 1\n- [x] A?\n\
                  ## Round 3\n- [ ] A?\n"
        .to_owned();

    let page = page_of(SET_ID, &files);

    let items = checklist_items(&page);
    assert_eq!(items[0].meta, [plain("also asked in round 3")]);
    assert_eq!(items[1].meta, [plain("also asked in round 1")]);
}

#[test]
fn a_checklist_item_carries_its_ticked_state_and_no_ticked_label() {
    let page = page_of(SET_ID, &criterion_one());

    let items = checklist_items(&page);
    assert_eq!(
        items.iter().map(|item| item.checked).collect::<Vec<_>>(),
        [true, false]
    );
    assert!(items.iter().all(|item| item.meta.is_empty()));
}

fn without(files: &Files, paths: &[&str]) -> Files {
    files
        .iter()
        .filter(|(path, _)| {
            !paths.iter().any(|removed| {
                removed
                    .strip_suffix('/')
                    .map_or(path == removed, |directory| {
                        path.starts_with(&format!("{directory}/"))
                    })
            })
        })
        .cloned()
        .collect()
}

fn groups(page: &SetPageDocument) -> &[Group] {
    match section(page, "Findings").map(|findings| &findings.content) {
        Some(SectionContent::Groups(groups)) => groups,
        Some(SectionContent::Entries(_)) | None => &[],
    }
}

#[test]
fn a_set_without_an_outline_or_findings_shows_no_outline_yet() {
    let files = without(&criterion_one(), &["outline.md", "findings/"]);

    let page = page_of(SET_ID, &files);

    assert_eq!(
        entries(section(&page, "Set"))[2],
        empty_note(
            "No outline yet",
            "Research rounds are planned in outline.md once the brief is \
             settled."
        )
    );
}

#[test]
fn a_set_with_findings_but_no_outline_notes_that_every_finding_is_unmatched() {
    let files = without(&criterion_one(), &["outline.md"]);

    let page = page_of(SET_ID, &files);

    assert_eq!(
        entries(section(&page, "Set"))[2],
        empty_note(
            "No outline.md",
            "Every finding is unmatched. The outline is read only when named \
             exactly outline.md; rename one named in another letter case, \
             such as Outline.md, which this page cannot show."
        )
    );
    assert_eq!(entries(section(&page, "Unmatched findings")).len(), 3);
}

#[test]
fn a_set_without_a_brief_notes_that_only_web_is_researched() {
    let files = without(&criterion_one(), &["brief.md"]);

    let page = page_of(SET_ID, &files);

    assert_eq!(
        entries(section(&page, "Set"))[1],
        empty_note(
            "No brief.md",
            "Only web is researched. The brief is read only when named exactly \
             brief.md; rename one named in another letter case, such as \
             Brief.md, which this page cannot show."
        )
    );
}

#[test]
fn a_set_without_a_synthesis_shows_the_synthesis_s_absence() {
    let files = without(&criterion_one(), &["synthesis.md"]);

    let page = page_of(SET_ID, &files);

    assert_eq!(
        entries(section(&page, "Set"))[3],
        empty_note(
            "No synthesis yet",
            "synthesis.md is written once the findings are in."
        )
    );
}

#[test]
fn a_set_without_findings_or_reports_shows_their_empty_sections() {
    let files = without(&criterion_one(), &["findings/", REPORT]);

    let page = page_of(SET_ID, &files);

    assert_eq!(
        section(&page, "Findings"),
        Some(&Section {
            title: "Findings".to_owned(),
            count: None,
            note: None,
            empty: Some(EmptyState {
                title: "No findings yet".to_owned(),
                body: plain(
                    "Findings appear here as each round is researched."
                ),
            }),
            content: SectionContent::Groups(vec![]),
        })
    );
    assert_eq!(
        section(&page, "Reports"),
        Some(&Section {
            title: "Reports".to_owned(),
            count: None,
            note: None,
            empty: Some(EmptyState {
                title: "No reports yet".to_owned(),
                body: plain(
                    "Reports answer questions from the corpus once there \
                     is one."
                ),
            }),
            content: SectionContent::Entries(vec![]),
        })
    );
}

#[test]
fn an_outlined_set_without_findings_shows_no_findings_yet() {
    let files = without(&criterion_one(), &["findings/"]);

    let page = page_of(SET_ID, &files);

    let findings = section(&page, "Findings");
    assert_eq!(
        findings.map(|findings| &findings.content),
        Some(&SectionContent::Groups(vec![]))
    );
    assert_eq!(
        findings
            .and_then(|findings| findings.empty.as_ref())
            .map(|e| e.title.as_str()),
        Some("No findings yet")
    );
}

#[test]
fn a_finding_without_a_profile_or_round_omits_those_tokens() {
    let mut files = criterion_one();
    files[3].1 = document("kind: finding\nquestion: How do agents plan?");

    let page = page_of(SET_ID, &files);

    let groups = groups(&page);
    let unstamped = groups[0]
        .entries
        .iter()
        .find(|entry| entry.href.as_deref() == Some(PLAN_WEB));
    assert_eq!(
        unstamped.map(|entry| (entry.tokens.clone(), entry.marks.clone())),
        Some((
            vec![muted("depth 1")],
            vec![mark(Tone::Quiet, "unassigned profile")]
        ))
    );
}

#[test]
fn a_focus_area_asked_in_no_round_has_no_subheading() {
    let mut files = criterion_one();
    files[2].1 = "---\nkind: outline\n---\n\n- [ ] Lead?\n".to_owned();

    let page = page_of(SET_ID, &files);

    let groups = groups(&page);
    assert_eq!(groups[0].subheading, None);
}

#[test]
fn a_focus_area_without_findings_shows_not_yet_researched() {
    let page = page_of(SET_ID, &criterion_one());

    let groups = groups(&page);
    assert_eq!(groups[1].empty, Some(plain("not yet researched")));
    assert_eq!(groups[0].empty, None);
}

#[test]
fn an_unmatched_finding_without_a_question_has_no_label() {
    let mut files = criterion_one();
    files[5].1 = document("kind: finding\nsource_profile: web\nround: 1");

    let page = page_of(SET_ID, &files);

    assert_eq!(entries(section(&page, "Unmatched findings"))[0].label, None);
}

#[test]
fn a_report_without_a_question_is_labelled_by_its_title() {
    let mut files = criterion_one();
    files[7].1 =
        document("kind: report\ntitle: Planning report\nrounds_covered: 2");
    files.push((
        "reports/untitled.md",
        document("kind: report\nrounds_covered: 2"),
    ));

    let page = page_of(SET_ID, &files);

    let labels: Vec<Option<corpus::set::page::Text>> =
        entries(section(&page, "Reports"))
            .iter()
            .map(|report| report.label.clone())
            .collect();
    assert_eq!(
        labels,
        [Some(plain("Planning report")), Some(plain("untitled.md"))]
    );
}

#[test]
fn a_member_s_date_is_the_first_ten_characters_of_its_stored_text() {
    let mut files = criterion_one();
    files[1].1 = document("kind: brief\ndate: \"2026-05-06T00:30:00+01:00\"");
    files[6].1 = document("kind: synthesis\nrounds_covered: 2\ndate: 2026");

    let page = page_of(SET_ID, &files);

    assert_eq!(
        member(&page, "brief.md").map(|brief| brief.marks.clone()),
        Some(vec![
            mark(Tone::Neutral, "brief"),
            mark(Tone::Neutral, "2026-05-06")
        ])
    );
    assert!(
        member(&page, "synthesis.md").is_some_and(|synthesis| synthesis
            .marks
            .iter()
            .all(|mark| mark.text != "2026"))
    );
}

#[test]
fn an_open_member_is_titled_by_its_title_or_its_file_name() {
    let mut files = criterion_one();
    files[1].1 = document("kind: brief\ntitle: \"Brief: LLM agent planning\"");
    files.push((
        "findings/notes.md",
        "---\ntitle: \"Scratch notes on planner benchmarks\"\n\
         kind: \"finding\"\n\nPlanBench isolates planning.\n"
            .to_owned(),
    ));

    let page = page_of(SET_ID, &files);

    let title =
        |path| member(&page, path).and_then(|member| member.title.clone());
    assert_eq!(
        title("brief.md").as_deref(),
        Some("Brief: LLM agent planning")
    );
    assert_eq!(title("findings/notes.md").as_deref(), Some("notes.md"));
}

#[test]
fn a_member_s_own_status_shows_only_under_a_trusted_manifest() {
    let mut files = criterion_one();
    files[1].1 = document("kind: brief\nstatus: complete");
    files[6].1 = document("kind: synthesis\nrounds_covered: 2\nstatus: draft");

    let trusted = page_of(SET_ID, &files);
    assert_eq!(
        member(&trusted, "brief.md").map(|brief| brief.marks.clone()),
        Some(vec![
            mark(Tone::Neutral, "brief"),
            mark(Tone::Stage(Stage::Fifth), "Complete"),
        ])
    );
    assert!(member(&trusted, "synthesis.md").is_some_and(|synthesis| {
        synthesis.marks.contains(&mark(Tone::Neutral, "draft"))
    }));

    files[0].1 = document("kind: manifest\nstatus: bogus");
    let untrusted = page_of(SET_ID, &files);
    assert_eq!(
        member(&untrusted, "brief.md").map(|brief| brief.marks.clone()),
        Some(vec![mark(Tone::Neutral, "brief")])
    );
}

#[test]
fn a_finding_stamped_depth_three_shows_depth_3() {
    let mut files = criterion_one();
    files[3].1 = document(
        "kind: finding\nquestion: How do agents plan?\nsource_profile: web\n\
         round: 1\ndepth: 3",
    );

    let page = page_of(SET_ID, &files);

    let groups = groups(&page);
    assert!(groups[0].entries[1].tokens.contains(&muted("depth 3")));
    assert!(groups[0].entries[0].tokens.contains(&muted("depth 1")));
}

#[test]
fn a_partial_report_shows_an_amber_coverage_mark() {
    let mut files = criterion_one();
    files[7].1 = document("kind: report\ncoverage: partial\nrounds_covered: 2");

    let page = page_of(SET_ID, &files);

    assert_eq!(
        entries(section(&page, "Reports"))[0].marks,
        [mark(Tone::Amber, "partial")]
    );
}

#[test]
fn an_unrecognised_coverage_shows_a_neutral_mark_with_its_text() {
    let mut files = criterion_one();
    files[7].1 = document("kind: report\ncoverage: mostly\nrounds_covered: 2");

    let page = page_of(SET_ID, &files);

    assert_eq!(
        entries(section(&page, "Reports"))[0].marks,
        [mark(Tone::Neutral, "mostly")]
    );
}

#[test]
fn an_untrusted_manifest_is_titled_by_the_set_id() {
    let page = page_of(
        SET_ID,
        &untrusted(&document("kind: manifest\ntitle: Kept?")),
    );

    assert_eq!(page.header.title, SET_ID);
}

#[test]
fn an_untrusted_manifest_omits_the_header_meta() {
    let page = page_of(SET_ID, &untrusted(&document("kind: manifest")));

    assert_eq!(page.header.meta, None);
}

#[test]
fn empty_unmatched_and_unrecognised_sections_are_omitted() {
    let page = page_of(SET_ID, &well_placed());

    let titles: Vec<&str> = page
        .sections
        .iter()
        .map(|section| section.title.as_str())
        .collect();
    assert_eq!(titles, ["Set", "Findings", "Reports"]);
}

#[test]
fn the_page_words_the_finding_count_and_outline_presence_the_reading_carries() {
    let files = without(&criterion_one(), &["outline.md", "findings/"]);
    let mut reading = reading_with(SET_ID, &files, OutlineText::Absent);
    reading.finding_count = 7;
    reading.outline_presence = OutlinePresence::MissingBesideFindings;

    let page = topic_page(&reading, &MemberSources::default());

    assert_eq!(page.header.meta, Some(plain("2 rounds · 7 findings")));
    assert_eq!(
        section(&page, "Findings").and_then(|findings| findings.count),
        Some(7)
    );
    assert_eq!(
        entries(section(&page, "Set"))[2],
        empty_note(
            "No outline.md",
            "Every finding is unmatched. The outline is read only when named \
             exactly outline.md; rename one named in another letter case, \
             such as Outline.md, which this page cannot show."
        )
    );
}

#[test]
fn the_page_shows_the_outline_s_absence_as_the_reading_states_it() {
    let files = without(&criterion_one(), &["outline.md"]);
    let mut reading = reading_with(SET_ID, &files, OutlineText::Absent);
    reading.outline_presence = OutlinePresence::NotYetOutlined;

    let page = topic_page(&reading, &MemberSources::default());

    assert_eq!(
        entries(section(&page, "Set"))[2],
        empty_note(
            "No outline yet",
            "Research rounds are planned in outline.md once the brief is \
             settled."
        )
    );
}

const FINDING: &str = "findings/01-a-web.md";
const FINDING_FRONTMATTER: &str =
    "---\nkind: finding\nquestion: A?\nsource_profile: web\nround: 1\n---\n";

fn sources_replacements<'d>(
    page: &'d SetPageDocument,
    path: &str,
) -> Vec<&'d Replacement> {
    member(page, path)
        .map(|member| {
            member
                .body
                .replacements
                .iter()
                .filter(|replacement| {
                    matches!(replacement.block, Block::Sources(_))
                })
                .collect()
        })
        .unwrap_or_default()
}

const fn sources_block(block: &Block) -> Option<&Sources> {
    match block {
        Block::Sources(sources) => Some(sources),
        Block::Checklist(_) => None,
    }
}

fn finding_body(section: &str) -> String {
    format!("{FINDING_FRONTMATTER}\n## Findings\n\nProse.\n\n{section}")
}

fn served_sources(section: &str) -> Option<Sources> {
    let mut files = well_placed();
    files[4].1 = finding_body(section);
    let page = page_of(SET_ID, &files);
    sources_replacements(&page, FINDING)
        .first()
        .and_then(|replacement| sources_block(&replacement.block))
        .cloned()
}

fn served_entries(lines: &str) -> Vec<SourceEntry> {
    served_sources(&format!("## Sources\n\n{lines}"))
        .map(|sources| sources.entries)
        .unwrap_or_default()
}

fn served_tiers(tier_texts: &[&str]) -> Vec<SourceTier> {
    let lines: Vec<String> = tier_texts
        .iter()
        .map(|tier| format!("- [T](https://a.example/) — {tier} — v\n"))
        .collect();
    served_entries(&lines.concat())
        .into_iter()
        .map(|entry| entry.tier)
        .collect()
}

fn tier_mark(tone: Tone, pip: Pip, label: &str, meaning: &str) -> Mark {
    Mark {
        pip: Some(pip),
        detail: Some(meaning.to_owned()),
        ..mark(tone, label)
    }
}

fn tier_three() -> Mark {
    tier_mark(Tone::Quiet, Pip::Faded, "tier-3", "unvetted")
}

fn tiered(
    base: Mark,
    retracted: bool,
    withdrawn: bool,
    also: &[&str],
) -> SourceTier {
    SourceTier::Tiered(Box::new(TieredSource {
        base,
        retracted: retracted.then(|| mark(Tone::Red, "retracted")),
        withdrawn: withdrawn.then(|| mark(Tone::Red, "withdrawn")),
        also: also.iter().map(|also| mark(Tone::Quiet, also)).collect(),
    }))
}

fn rejected(text: &str) -> SourceTier {
    SourceTier::Rejected(RejectedTier {
        label: "unrecognised tier".to_owned(),
        text: text.to_owned(),
    })
}

fn pair(key: &str, value: &str) -> SourceMetadataPair {
    SourceMetadataPair {
        key: key.to_owned(),
        value: value.to_owned(),
    }
}

#[test]
fn every_kind_of_topic_research_document_serves_its_sources() {
    let mut files = well_placed();
    files.extend([
        ("reports/06-e-web.md", finding("E?", "web", 1)),
        ("findings/05-d-web.md", "No frontmatter.\n".to_owned()),
    ]);
    for (_, text) in &mut files {
        text.push_str(
            "\n## Sources\n\n- [T](https://a.example/) — tier-1 — v\n",
        );
    }

    let page = page_of(SET_ID, &files);

    for (path, _) in &files {
        let titles: Vec<Vec<&str>> = sources_replacements(&page, path)
            .iter()
            .filter_map(|replacement| sources_block(&replacement.block))
            .map(|sources| {
                sources
                    .entries
                    .iter()
                    .map(|entry| entry.title.as_str())
                    .collect()
            })
            .collect();
        assert_eq!(titles, [["T"]], "{path}");
    }
}

#[test]
fn a_sources_heading_inside_a_code_fence_is_still_a_section() {
    let mut files = well_placed();
    files[6].1 = "---\nkind: report\nquestion: Scope?\n---\n\n```\n\
                  ## Sources\n- [T](https://a.example/) — tier-1 — v\n```\n"
        .to_owned();

    let page = page_of(SET_ID, &files);

    let first_lines: Vec<usize> =
        sources_replacements(&page, "reports/scope.md")
            .iter()
            .map(|replacement| replacement.first_line)
            .collect();
    assert_eq!(first_lines, [7]);
}

#[test]
fn a_tier_is_served_as_marks() {
    let expected = [
        (
            "tier-1",
            tier_mark(
                Tone::Accent,
                Pip::Filled,
                "tier-1",
                "authoritative primary",
            ),
        ),
        (
            "tier-2",
            tier_mark(
                Tone::Strong,
                Pip::Hollow,
                "tier-2",
                "reputable secondary",
            ),
        ),
        ("tier-3", tier_three()),
    ];
    for (written, base) in expected {
        assert_eq!(
            served_tiers(&[written]),
            [tiered(base, false, false, &[])],
            "{written}"
        );
    }
}

#[test]
fn retracted_and_withdrawn_are_marks() {
    assert_eq!(
        served_tiers(&[
            "tier-3 (retracted)",
            "tier-3 (withdrawn)",
            "tier-3 (retracted; withdrawn; also tier-1)",
            "tier-1 (retracted)",
        ]),
        [
            tiered(tier_three(), true, false, &[]),
            tiered(tier_three(), false, true, &[]),
            tiered(tier_three(), true, true, &["also tier-1"]),
            tiered(
                tier_mark(
                    Tone::Accent,
                    Pip::Filled,
                    "tier-1",
                    "authoritative primary"
                ),
                true,
                false,
                &[]
            ),
        ]
    );
}

#[test]
fn also_tiers_are_marks_in_written_order() {
    assert_eq!(
        served_tiers(&["tier-3 (also tier-2, tier-1)"]),
        [tiered(
            tier_three(),
            false,
            false,
            &["also tier-2", "also tier-1"]
        )]
    );
}

#[test]
fn the_work_item_s_composite_source_is_served_field_by_field() {
    let entries = served_entries(
        "- [One](https://a.example/1) — tier-1 — a\n\
         - [Two](https://a.example/2) — tier-2 — b\n\
         - [Blog post](https://blog.example/post) — tier-3 (retracted; also \
         tier-2, tier-1) — Example Blog\n  - doi: 10.1/x\n  \
         - accessed: 2026-10-24\n",
    );

    assert_eq!(
        entries.get(2),
        Some(&SourceEntry {
            title: "Blog post".to_owned(),
            url: WebAddress::parse("https://blog.example/post"),
            tier: tiered(
                tier_three(),
                true,
                false,
                &["also tier-2", "also tier-1"]
            ),
            venue: Some("Example Blog".to_owned()),
            metadata: vec![
                pair("doi", "10.1/x"),
                pair("accessed", "2026-10-24")
            ],
        })
    );
}

#[test]
fn a_rejected_tier_is_served_as_written() {
    let entries = served_entries(
        "- [One](https://a.example/1) — tier-1 — a\n\
         - [Two](https://a.example/2) — tier-4 — b\n\
         - [Three](https://a.example/3) — tier-3 (unknown) — c\n",
    );

    assert_eq!(
        entries
            .iter()
            .map(|entry| entry.title.as_str())
            .collect::<Vec<_>>(),
        ["One", "Two", "Three"]
    );
    assert_eq!(
        entries[1],
        SourceEntry {
            title: "Two".to_owned(),
            url: WebAddress::parse("https://a.example/2"),
            tier: rejected("tier-4"),
            venue: Some("b".to_owned()),
            metadata: Vec::new(),
        }
    );
    assert_eq!(entries[2].tier, rejected("tier-3 (unknown)"));
}

#[test]
fn a_missing_venue_is_none() {
    let entries = served_entries("- [T](https://a.example/) — tier-2\n");

    assert_eq!(
        entries.iter().map(|entry| &entry.venue).collect::<Vec<_>>(),
        [&None]
    );
}

#[test]
fn a_source_listed_twice_is_served_twice() {
    let line = "- [T](https://a.example/) — tier-2 — v\n";

    let entries = served_entries(&format!("{line}{line}"));

    assert_eq!(entries.len(), 2);
    assert_eq!(entries[0], entries[1]);
}

#[test]
fn metadata_is_served_in_written_order() {
    let entries = served_entries(
        "- [A](https://a.example/) — tier-1 — v\n  - doi: 10.7717/peerj.4375\n  \
         - accessed: 2026-10-24\n- [B](https://b.example/) — tier-2 — v\n",
    );

    assert_eq!(
        entries
            .iter()
            .map(|entry| entry.metadata.clone())
            .collect::<Vec<_>>(),
        [
            vec![
                pair("doi", "10.7717/peerj.4375"),
                pair("accessed", "2026-10-24")
            ],
            Vec::new(),
        ]
    );
}

#[test]
fn only_web_addresses_are_served() {
    let written = [
        "https://a.example/",
        "http://b.example/",
        "javascript:void0",
        "data:text/html,x",
        "relative/page",
    ];
    let lines: Vec<String> = written
        .iter()
        .enumerate()
        .map(|(at, url)| format!("- [T{at}]({url}) — tier-2 — v\n"))
        .collect();

    let entries = served_entries(&lines.concat());

    assert_eq!(
        entries
            .iter()
            .map(|entry| entry.title.as_str())
            .collect::<Vec<_>>(),
        ["T0", "T1", "T2", "T3", "T4"]
    );
    assert_eq!(
        entries
            .iter()
            .map(|entry| entry.url.as_ref().map(WebAddress::as_str))
            .collect::<Vec<_>>(),
        [
            Some("https://a.example/"),
            Some("http://b.example/"),
            None,
            None,
            None
        ]
    );
}

#[test]
fn a_sources_block_says_that_its_links_open_in_a_new_tab() {
    let sources =
        served_sources("## Sources\n\n- [T](https://a.example/) — tier-2\n");

    assert_eq!(
        sources.map(|sources| sources.link_opens_in_new_tab),
        Some("opens in a new tab".to_owned())
    );
}

#[test]
fn the_state_table() {
    let entry = "- [T](https://a.example/) — tier-2 — v\n";
    let prose = "Some prose.\n";
    let shown = |section: &str| {
        served_sources(section).map(|sources| {
            (
                sources.entries.len(),
                sources.empty_state,
                sources.unread.map(|unread| unread.lines),
            )
        })
    };
    let empty = Some("No sources found.".to_owned());
    let unread = Some(vec!["Some prose.".to_owned()]);

    assert_eq!(shown("## Appendix\n"), None);
    assert_eq!(
        shown("## Sources\n\nNone found.\n"),
        Some((0, empty.clone(), None))
    );
    assert_eq!(
        shown(&format!("## Sources\n\n{prose}None found.\n")),
        Some((0, empty.clone(), unread.clone()))
    );
    assert_eq!(
        shown(&format!("## Sources\n\n{entry}")),
        Some((1, None, None))
    );
    assert_eq!(
        shown(&format!("## Sources\n\n{prose}{entry}")),
        Some((1, None, unread))
    );
    assert_eq!(
        shown(&format!("## Sources\n\n{entry}{prose}")),
        Some((1, None, None))
    );
    assert_eq!(
        shown("## Sources\n\n- a note\n"),
        Some((0, None, Some(vec!["- a note".to_owned()])))
    );
    assert_eq!(shown("## Sources\n"), Some((0, empty, None)));
}

#[test]
fn unread_lines_are_served_exactly() {
    let unread = |lines: &str| {
        served_sources(&format!("## Sources\n\n{lines}"))
            .and_then(|sources| sources.unread)
    };

    assert_eq!(
        unread("### Notes\n  - doi: 10.1/x\n"),
        Some(UnreadLines {
            summary: "2 lines in this section could not be read".to_owned(),
            lines: vec!["### Notes".to_owned(), "  - doi: 10.1/x".to_owned()],
        })
    );
    assert_eq!(
        unread("- a note\n").map(|unread| unread.summary),
        Some("1 line in this section could not be read".to_owned())
    );
}

#[test]
fn the_sources_replacement_spans_the_section() {
    let span = |body: String| {
        let mut files = well_placed();
        files[4].1 = body;
        let page = page_of(SET_ID, &files);
        sources_replacements(&page, FINDING)
            .iter()
            .map(|replacement| (replacement.first_line, replacement.last_line))
            .collect::<Vec<_>>()
    };
    let between = finding_body(
        "## Sources\n\n- [T](https://a.example/) — tier-2 — v\n\n\
         ## Appendix\n\nMore.\n",
    );

    assert_eq!(span(between.clone()), [(12, 14)]);
    assert_eq!(
        span(finding_body(
            "## Sources\n\n- [T](https://a.example/) — tier-2 — v\n"
        )),
        [(12, 14)]
    );
    assert_eq!(span(between.replace('\n', "\r\n")), [(12, 14)]);
}

#[test]
fn an_outline_orders_its_checklist_and_sources() {
    let kinds = |rounds_and_sources: &str| {
        let mut files = well_placed();
        files[2].1 = format!("---\nkind: outline\n---\n\n{rounds_and_sources}");
        let page = page_of(SET_ID, &files);
        member(&page, "outline.md")
            .map(|outline| {
                outline
                    .body
                    .replacements
                    .iter()
                    .map(|replacement| match replacement.block {
                        Block::Checklist(_) => "checklist",
                        Block::Sources(_) => "sources",
                    })
                    .collect::<Vec<_>>()
            })
            .unwrap_or_default()
    };
    let round_one = "## Round 1\n- [ ] A? — profiles: web\n";
    let sources = "## Sources\n\nNone found.\n";

    assert_eq!(
        kinds(&format!("{round_one}\n{sources}")),
        ["checklist", "sources"]
    );
    assert_eq!(
        kinds(&format!("{sources}\n{round_one}")),
        ["sources", "checklist"]
    );
    assert_eq!(
        kinds(&format!(
            "{round_one}\n{sources}\n## Round 2\n- [ ] B? — profiles: web\n"
        )),
        ["checklist"]
    );
    assert_eq!(
        kinds(&format!("## Sources\n\n- [ ] Lead?\n{round_one}")),
        ["checklist"]
    );
}

#[test]
fn an_unreadable_body_serves_no_sources() {
    let mut files = well_placed();
    files[4].1 = finding_body("## Sources\n\nNone found.\n");
    let bodies: Bodies = files
        .iter()
        .map(|(path, text)| {
            let body = if *path == FINDING {
                BodyRead::Unreadable
            } else {
                BodyRead::Read(text.clone())
            };
            ((*path).to_owned(), body)
        })
        .collect();
    let outline = OutlineText::Read(files[2].1.clone());

    let page = topic_page(
        &reading_with(SET_ID, &files, outline),
        &MemberSources::read_from(&snapshot(SET_ID, &files), &bodies),
    );

    assert_eq!(
        member(&page, FINDING).map(|finding| &finding.body),
        Some(&MemberBody::default())
    );
}
