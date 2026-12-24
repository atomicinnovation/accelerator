#![allow(clippy::too_many_lines)]

mod support;

use std::error::Error;
use std::path::Path;

use corpus::set::page::Block;
use corpus::set::page::Bodies;
use corpus::set::page::BodyRead;
use corpus::set::page::Checklist;
use corpus::set::page::ChecklistGroup;
use corpus::set::page::ChecklistItem;
use corpus::set::page::Details;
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
use corpus::set::page::SetPresenter;
use corpus::set::page::Stage;
use corpus::set::page::Tone;
use research_views::topic_presenter::TopicPresenter;
use support::bodies_of;
use support::chip;
use support::document;
use support::emphasis;
use support::entries;
use support::labelled;
use support::lap;
use support::mark;
use support::muted;
use support::plain;
use support::presentation;
use support::section;
use support::snapshot;
use support::split;
use support::Files;
use support::ROOT;

type TestError = Box<dyn Error>;

fn presented(files: &[(&str, String)]) -> SetPageDocument {
    let set = snapshot(lap::SET_ID, files);
    let every_body = bodies_of(files);
    let bodies: Bodies = TopicPresenter
        .bodies_needed(&set)
        .into_iter()
        .filter_map(|path| {
            let body = every_body.body(&path)?.clone();
            Some((path, body))
        })
        .collect();
    TopicPresenter.present(&set, &bodies)
}

#[test]
fn the_presenter_presents_the_topic_research_set_as_its_topic_view() {
    assert!(std::ptr::eq(
        TopicPresenter.declaration(),
        &raw const research_declarations::topic::SET
    ));
    assert_eq!(TopicPresenter.name(), "topic");
}

#[test]
fn the_presenter_asks_for_every_document_of_the_set() {
    let every_path = |files: &Files| {
        let mut paths: Vec<String> =
            files.iter().map(|(path, _)| (*path).to_owned()).collect();
        paths.sort();
        paths
    };
    let asked_for = |files: &Files| {
        let mut paths =
            TopicPresenter.bodies_needed(&snapshot(lap::SET_ID, files));
        paths.sort();
        paths
    };

    let recognised = lap::base();
    assert_eq!(asked_for(&recognised), every_path(&recognised));

    let mut unrecognised = lap::base();
    unrecognised[2].1 = unrecognised[2].1.replace("kind: \"outline\"\n", "");
    assert_eq!(asked_for(&unrecognised), every_path(&unrecognised));
}

#[test]
fn an_outline_body_the_route_could_not_read_is_unreadable() {
    let set = snapshot(lap::SET_ID, &lap::base());
    let bodies: Bodies =
        std::iter::once(("outline.md".to_owned(), BodyRead::Unreadable))
            .collect();

    let page = TopicPresenter.present(&set, &bodies);

    let outline = page
        .members
        .iter()
        .find(|member| member.path == "outline.md");
    assert!(outline.is_some_and(|outline| outline.body.unreadable.is_some()));
}

#[test]
fn no_member_body_appears_in_the_topic_page() {
    let mut files = lap::base();
    files[2].1 = format!(
        "---\nkind: outline\n---\n\nMARKER-BEFORE-ROUNDS\n\n\
         ## Round 1\n- [x] {} — profiles: web, openalex\n\n\
         MARKER-BETWEEN-ROUNDS\n\n## Round 2\n- [x] {} — profiles: web\n\n\
         MARKER-AFTER-ITEMS\n",
        lap::DECOMPOSE,
        lap::BENCHMARKS
    );
    for (at, (path, text)) in files.iter_mut().enumerate() {
        if *path != "outline.md" {
            *text = after_frontmatter(text, &format!("MARKER-MEMBER-{at}\n"));
            text.push_str(
                "\n## Sources\n\n- [T](https://a.example/) — tier-1 — v\n",
            );
        }
    }
    let set = snapshot(lap::SET_ID, &files);

    let page = TopicPresenter.present(&set, &bodies_of(&files));

    let rendered = format!("{page:?}");
    assert!(!rendered.contains("MARKER"), "{rendered}");
    assert!(rendered.contains("Round 1"), "the outline was read");
}

fn after_frontmatter(text: &str, inserted: &str) -> String {
    let closing = "\n---\n";
    text.find(closing).map_or_else(
        || format!("{inserted}{text}"),
        |at| {
            let (frontmatter, body) = text.split_at(at + closing.len());
            format!("{frontmatter}{inserted}{body}")
        },
    )
}

#[test]
fn the_presenter_serves_the_sources_of_the_bodies_it_read() {
    let mut files = lap::base();
    files[3].1.push_str(
        "\n## Sources\n\n- [Survey](https://a.example/) — tier-2 — v\n",
    );
    let path = files[3].0;

    let page = presented(&files);

    let titles: Vec<&str> = page
        .members
        .iter()
        .filter(|member| member.path == path)
        .flat_map(|member| &member.body.replacements)
        .filter_map(|replacement| match &replacement.block {
            Block::Sources(sources) => Some(&sources.entries),
            Block::Checklist(_) => None,
        })
        .flatten()
        .map(|entry| entry.title.as_str())
        .collect();
    assert_eq!(titles, ["Survey"]);
}

#[test]
fn the_topic_page_places_findings_as_the_comparison_table_says(
) -> Result<(), TestError> {
    let table = std::fs::read_to_string(
        Path::new(env!("CARGO_MANIFEST_DIR"))
            .join("../research/tests/fixtures/question-comparisons.tsv"),
    )?;
    let mut rows = table.lines().filter(|line| !line.starts_with('#'));
    assert_eq!(rows.next(), Some("first\tsecond\tverdict"));
    let rows: Vec<&str> = rows.collect();
    assert_eq!(rows.len(), 5, "the comparison table lost or gained rows");

    for row in rows {
        let columns: Vec<String> = row
            .split('\t')
            .map(|column| column.replace('␠', " "))
            .collect();
        let [first, second, verdict] = columns.as_slice() else {
            return Err(format!("{row:?} has not three columns").into());
        };
        let files: Files = vec![
            (ROOT, document("kind: manifest\nstatus: researching")),
            (
                "outline.md",
                format!(
                    "---\nkind: outline\n---\n\n## Round 1\n- [ ] {first}\n"
                ),
            ),
            (
                "findings/01-a-web.md",
                document(&format!(
                    "kind: finding\nquestion: {second:?}\nsource_profile: web"
                )),
            ),
        ];

        let page = presented(&files);

        let unmatched = entries(section(&page, "Unmatched findings")).len();
        let expected = usize::from(verdict.as_str() == "unequal");
        assert_eq!(unmatched, expected, "{row:?}");
    }
    Ok(())
}

fn finding_entry(path: &str, profile: &str, depth: u32, round: u32) -> Entry {
    Entry {
        tokens: vec![
            emphasis(profile),
            muted(&format!("depth {depth}")),
            muted(&format!("round {round}")),
        ],
        reveal: Reveal::WhileOpen,
        ..Entry::link(path)
    }
}

fn level_note_entry(
    lineage: &str,
    question: &str,
    follow_ups: &[&str],
) -> Entry {
    let level = lineage.split('-').next().unwrap_or_default();
    Entry {
        label: Some(plain(question)),
        tag: Some(lineage.to_owned()),
        tokens: vec![muted(&format!("level {level}"))],
        notes: if follow_ups.is_empty() {
            vec![plain("no follow-ups")]
        } else {
            vec![]
        },
        details: (!follow_ups.is_empty()).then(|| Details {
            heading: "follow-ups".to_owned(),
            items: follow_ups
                .iter()
                .map(|follow_up| plain(follow_up))
                .collect(),
        }),
        ..Entry::link(&format!("{}/{lineage}.md", lap::LEVELS))
    }
}

fn findings_groups() -> Vec<Group> {
    let path = lap::finding_path;
    let group = |tag: &str, heading: &str, round: u32, entries| Group {
        tag: Some(tag.to_owned()),
        heading: heading.to_owned(),
        subheading: Some(format!("round {round}")),
        empty: None,
        entries,
    };
    vec![
        group(
            "Q1",
            lap::DECOMPOSE,
            1,
            vec![
                finding_entry(
                    &path(1, lap::DECOMPOSE, "openalex"),
                    "openalex",
                    1,
                    1,
                ),
                Entry {
                    children: vec![
                        level_note_entry(
                            "1",
                            lap::DECOMPOSE,
                            &[lap::FU1, lap::FU2],
                        ),
                        level_note_entry("2-1", lap::FU1, &[lap::FU3]),
                        level_note_entry("2-2", lap::FU2, &[]),
                        level_note_entry("3-1-1", lap::FU3, &[]),
                    ],
                    ..finding_entry(
                        &path(1, lap::DECOMPOSE, "web"),
                        "web",
                        3,
                        1,
                    )
                },
            ],
        ),
        group(
            "Q2",
            lap::FRAMEWORKS,
            1,
            vec![finding_entry(&path(2, lap::FRAMEWORKS, "web"), "web", 1, 1)],
        ),
        group(
            "Q3",
            lap::RECOVER,
            1,
            vec![
                finding_entry(
                    &path(3, lap::RECOVER, "openalex"),
                    "openalex",
                    1,
                    1,
                ),
                finding_entry(&path(3, lap::RECOVER, "web"), "web", 1, 1),
            ],
        ),
        group(
            "Q4",
            lap::BENCHMARKS,
            2,
            vec![
                finding_entry(
                    &path(4, lap::BENCHMARKS, "openalex"),
                    "openalex",
                    1,
                    2,
                ),
                finding_entry(&path(4, lap::BENCHMARKS, "web"), "web", 1, 2),
            ],
        ),
        group(
            "Q5",
            lap::CONTEXT,
            2,
            vec![
                finding_entry(
                    &path(5, lap::CONTEXT, "openalex"),
                    "openalex",
                    1,
                    2,
                ),
                finding_entry(&path(5, lap::CONTEXT, "web"), "web", 1, 2),
            ],
        ),
        group(
            "Q6",
            lap::HARDWARE,
            3,
            vec![finding_entry(&path(6, lap::HARDWARE, "web"), "web", 1, 3)],
        ),
    ]
}

fn outline_checklist() -> Replacement {
    let path = lap::finding_path;
    let researched = |profile: &str, finding: String| {
        chip(
            Tone::Accent,
            Pip::Filled,
            profile,
            "researched",
            Some(&finding),
        )
    };
    let item = |tag: &str, question: &str, chips| ChecklistItem {
        checked: true,
        tag: Some(tag.to_owned()),
        text: plain(question),
        meta: vec![],
        chips,
    };
    let both = |index, question| {
        vec![
            researched("web", path(index, question, "web")),
            researched("openalex", path(index, question, "openalex")),
        ]
    };
    Replacement {
        first_line: 12,
        last_line: 20,
        block: Block::Checklist(Checklist {
            summary: Some(plain(
                "3 rounds · 6 outline items · 10 of 10 pairs researched",
            )),
            groups: vec![
                ChecklistGroup {
                    heading: Some("Round 1".to_owned()),
                    items: vec![
                        item("Q1", lap::DECOMPOSE, both(1, lap::DECOMPOSE)),
                        item(
                            "Q2",
                            lap::FRAMEWORKS,
                            vec![researched(
                                "web",
                                path(2, lap::FRAMEWORKS, "web"),
                            )],
                        ),
                        item("Q3", lap::RECOVER, both(3, lap::RECOVER)),
                    ],
                },
                ChecklistGroup {
                    heading: Some("Round 2".to_owned()),
                    items: vec![
                        item("Q4", lap::BENCHMARKS, both(4, lap::BENCHMARKS)),
                        item("Q5", lap::CONTEXT, both(5, lap::CONTEXT)),
                    ],
                },
                ChecklistGroup {
                    heading: Some("Round 3".to_owned()),
                    items: vec![item(
                        "Q6",
                        lap::HARDWARE,
                        vec![researched("web", path(6, lap::HARDWARE, "web"))],
                    )],
                },
            ],
        }),
    }
}

struct MemberMarks {
    status: Option<Mark>,
}

impl MemberMarks {
    fn of(trusted: bool) -> Self {
        Self {
            status: trusted
                .then(|| mark(Tone::Stage(Stage::Fifth), "Complete")),
        }
    }

    fn marks(&self, leading: Vec<Mark>, trailing: Vec<Mark>) -> Vec<Mark> {
        leading
            .into_iter()
            .chain(self.status.clone())
            .chain(trailing)
            .collect()
    }

    fn finding(
        &self,
        index: u32,
        question: &str,
        profile: &str,
        date: &str,
    ) -> MemberPresentation {
        presentation(
            &lap::finding_path(index, question, profile),
            &format!("Finding: {question}"),
            self.marks(
                vec![mark(Tone::Neutral, "finding")],
                vec![mark(Tone::Neutral, date)],
            ),
        )
    }

    fn report(
        &self,
        path: &str,
        question: &str,
        coverage: Mark,
        stale: Option<Mark>,
        date: &str,
    ) -> MemberPresentation {
        presentation(
            path,
            &format!("Report: {question}"),
            self.marks(
                vec![mark(Tone::Neutral, "report")],
                [Some(coverage), stale, Some(mark(Tone::Neutral, date))]
                    .into_iter()
                    .flatten()
                    .collect(),
            ),
        )
    }
}

fn level_note_member(lineage: &str, question: &str) -> MemberPresentation {
    presentation(
        &format!("{}/{lineage}.md", lap::LEVELS),
        question,
        vec![mark(Tone::Neutral, "level-note")],
    )
}

fn lap_members(
    trusted: bool,
    manifest: MemberPresentation,
    stale_context: bool,
) -> Vec<MemberPresentation> {
    let marks = MemberMarks::of(trusted);
    let stale = stale_context
        .then(|| split(Tone::Amber, "stale", "covers 2 of 3 rounds"));
    vec![
        presentation(
            "brief.md",
            "Brief: LLM Agent Planning",
            marks.marks(
                vec![mark(Tone::Neutral, "brief")],
                vec![mark(Tone::Neutral, "2026-05-05")],
            ),
        ),
        marks.finding(1, lap::DECOMPOSE, "openalex", "2026-05-06"),
        level_note_member("1", lap::DECOMPOSE),
        level_note_member("2-1", lap::FU1),
        level_note_member("2-2", lap::FU2),
        level_note_member("3-1-1", lap::FU3),
        marks.finding(1, lap::DECOMPOSE, "web", "2026-05-06"),
        marks.finding(2, lap::FRAMEWORKS, "web", "2026-05-07"),
        marks.finding(3, lap::RECOVER, "openalex", "2026-05-07"),
        marks.finding(3, lap::RECOVER, "web", "2026-05-07"),
        marks.finding(4, lap::BENCHMARKS, "openalex", "2026-05-09"),
        marks.finding(4, lap::BENCHMARKS, "web", "2026-05-09"),
        marks.finding(5, lap::CONTEXT, "openalex", "2026-05-10"),
        marks.finding(5, lap::CONTEXT, "web", "2026-05-10"),
        marks.finding(6, lap::HARDWARE, "web", "2026-05-11"),
        manifest,
        MemberPresentation {
            body: MemberBody {
                replacements: vec![outline_checklist()],
                unreadable: None,
            },
            ..presentation(
                "outline.md",
                "Outline: LLM Agent Planning",
                marks.marks(
                    vec![mark(Tone::Neutral, "outline")],
                    vec![mark(Tone::Neutral, "2026-05-05")],
                ),
            )
        },
        marks.report(
            lap::PLAN_REPORT,
            "How do LLM agents plan multi-step tasks?",
            mark(Tone::Green, "answered"),
            None,
            "2026-05-12",
        ),
        marks.report(
            lap::CONTEXT_REPORT,
            "What limits agent context windows?",
            mark(Tone::Green, "answered"),
            stale,
            "2026-05-10",
        ),
        marks.report(
            lap::GPU_REPORT,
            "Which GPUs train agent models fastest?",
            mark(Tone::Amber, "partial"),
            None,
            "2026-05-12",
        ),
        presentation(
            "synthesis.md",
            "Synthesis: LLM Agent Planning",
            marks.marks(
                vec![mark(Tone::Neutral, "synthesis")],
                vec![mark(Tone::Neutral, "2026-05-12")],
            ),
        ),
    ]
}

fn set_section() -> Section {
    Section {
        title: "Set".to_owned(),
        count: None,
        note: None,
        empty: None,
        content: SectionContent::Entries(vec![
            labelled("Manifest", ROOT),
            labelled("Brief", "brief.md"),
            labelled("Outline", "outline.md"),
            labelled("Synthesis", "synthesis.md"),
        ]),
    }
}

fn reports_section(stale_context: bool) -> Section {
    let report = |path: &str, question: &str, marks| Entry {
        label: Some(plain(question)),
        marks,
        ..Entry::link(path)
    };
    Section {
        title: "Reports".to_owned(),
        count: Some(3),
        note: None,
        empty: None,
        content: SectionContent::Entries(vec![
            report(
                lap::PLAN_REPORT,
                "How do LLM agents plan multi-step tasks?",
                vec![mark(Tone::Green, "answered")],
            ),
            report(
                lap::CONTEXT_REPORT,
                "What limits agent context windows?",
                [
                    Some(mark(Tone::Green, "answered")),
                    stale_context.then(|| {
                        split(Tone::Amber, "stale", "covers 2 of 3 rounds")
                    }),
                ]
                .into_iter()
                .flatten()
                .collect(),
            ),
            report(
                lap::GPU_REPORT,
                "Which GPUs train agent models fastest?",
                vec![mark(Tone::Amber, "partial")],
            ),
        ]),
    }
}

fn findings_section(count: u32) -> Section {
    Section {
        title: "Findings".to_owned(),
        count: Some(count),
        note: None,
        empty: None,
        content: SectionContent::Groups(findings_groups()),
    }
}

#[test]
fn the_fixture_of_view_7_lays_out_as_the_rendering_shows() {
    let page = presented(&lap::view_7());

    let unrecognised = |path: &str, reason: &str| Entry {
        path: Some(path.to_owned()),
        notes: vec![plain(reason)],
        ..Entry::link(path)
    };
    let unrecognised_mark =
        |reason: &str| split(Tone::Red, "unrecognised", reason);
    let synthesised = mark(Tone::Stage(Stage::Fourth), "Synthesised");
    let complete = mark(Tone::Stage(Stage::Fifth), "Complete");
    let mut members = lap_members(
        true,
        presentation(
            ROOT,
            "Research Topic: LLM Agent Planning",
            vec![
                mark(Tone::Neutral, "manifest"),
                synthesised.clone(),
                mark(Tone::Neutral, "2026-05-05"),
            ],
        ),
        true,
    );
    let orphaned = "no recognised finding at findings/\
                    09-how-do-agents-share-plans-across-sessions-web.md";
    let extra = [
        presentation(
            lap::TRACES_FINDING,
            &format!("Finding: {}", lap::TRACES),
            vec![
                mark(Tone::Neutral, "finding"),
                complete.clone(),
                mark(Tone::Neutral, "2026-05-11"),
            ],
        ),
        presentation(
            lap::ORPHAN,
            "How do agents share plans across sessions?",
            vec![unrecognised_mark(orphaned)],
        ),
        presentation(
            "findings/m.md",
            "Research Topic: LLM Agent Planning (copy)",
            vec![
                unrecognised_mark(
                    "kind \u{201c}manifest\u{201d} is not a member kind",
                ),
                synthesised.clone(),
            ],
        ),
        presentation(
            "findings/notes.md",
            "notes.md",
            vec![unrecognised_mark("frontmatter could not be parsed")],
        ),
        presentation(
            "findings/scratch.md",
            "scratch.md",
            vec![unrecognised_mark("no kind declared")],
        ),
        presentation(
            lap::MISPLACED,
            &format!("Finding: {}", lap::FRAMEWORKS),
            vec![
                unrecognised_mark("a finding belongs in findings/"),
                complete.clone(),
                mark(Tone::Neutral, "2026-05-07"),
            ],
        ),
        presentation(
            lap::MISNAMED,
            "Report: Do planners need tool traces?",
            vec![
                unrecognised_mark(
                    "extension in the wrong case; rename it to \
                     do-planners-need-tool-traces.md",
                ),
                complete,
                mark(Tone::Neutral, "2026-05-12"),
            ],
        ),
    ];
    members.extend(extra);
    members.sort_by(|a, b| a.path.cmp(&b.path));

    assert_eq!(
        page,
        SetPageDocument {
            header: PageHeader {
                title: "Research Topic: LLM Agent Planning".to_owned(),
                marks: vec![synthesised],
                meta: Some(plain("3 rounds · 11 findings")),
            },
            banner: None,
            default_member: Some("synthesis.md".to_owned()),
            sections: vec![
                set_section(),
                findings_section(11),
                Section {
                    title: "Unmatched findings".to_owned(),
                    count: Some(1),
                    note: Some(plain("question not in the outline")),
                    empty: None,
                    content: SectionContent::Entries(vec![Entry {
                        label: Some(plain(lap::TRACES)),
                        ..finding_entry(lap::TRACES_FINDING, "web", 1, 3)
                    }]),
                },
                reports_section(true),
                Section {
                    title: "Unrecognised documents".to_owned(),
                    count: Some(6),
                    note: None,
                    empty: None,
                    content: SectionContent::Entries(vec![
                        unrecognised(lap::ORPHAN, orphaned),
                        unrecognised(
                            "findings/m.md",
                            "kind \u{201c}manifest\u{201d} is not a member \
                             kind",
                        ),
                        unrecognised(
                            "findings/notes.md",
                            "frontmatter could not be parsed",
                        ),
                        unrecognised("findings/scratch.md", "no kind declared"),
                        unrecognised(
                            lap::MISPLACED,
                            "a finding belongs in findings/",
                        ),
                        unrecognised(
                            lap::MISNAMED,
                            "extension in the wrong case; rename it to \
                             do-planners-need-tool-traces.md",
                        ),
                    ]),
                },
            ],
            members,
        }
    );
}

#[test]
fn the_fixture_of_view_9_lays_out_as_the_rendering_shows() {
    let page = presented(&lap::view_9());

    assert_eq!(
        page,
        SetPageDocument {
            header: PageHeader {
                title: lap::SET_ID.to_owned(),
                marks: vec![mark(Tone::Red, "set error in manifest.md")],
                meta: None,
            },
            banner: Some(Notice {
                tone: NoticeTone::Error,
                title: Some("Set manifest unreadable".to_owned()),
                body: plain(
                    "manifest.md has frontmatter that could not be parsed, so \
                     this set has no status. Every member is still listed.",
                ),
                link: Some(Link {
                    href: ROOT.to_owned(),
                    text: "Open manifest.md".to_owned(),
                }),
            }),
            default_member: Some("brief.md".to_owned()),
            sections: vec![
                set_section(),
                findings_section(10),
                reports_section(false),
            ],
            members: lap_members(
                false,
                presentation(
                    ROOT,
                    "manifest.md",
                    vec![mark(Tone::Neutral, "manifest")],
                ),
                false,
            ),
        }
    );
}
