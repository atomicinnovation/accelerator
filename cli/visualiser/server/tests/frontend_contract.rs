//! Pins the JSON the frontend's set, set view and doc type types describe,
//! so a change to either side shows up as a change to the shared fixture.

use std::path::{Path, PathBuf};
use std::sync::Arc;

use accelerator_visualiser::activity::Activity;
use accelerator_visualiser::server::{build_router, AppState};
use axum::body::Body;
use axum::http::{Request, StatusCode};
use common::{journal_cfg, JOURNAL, JOURNALS_DIR};
use corpus::set::page::{
    Block, Bodies, Checklist, ChecklistGroup, ChecklistItem, Details,
    EmptyState, Entry, Group, Link, Mark, MemberBody, MemberPresentation,
    Notice, NoticeTone, PageHeader, Pip, RejectedTier, Replacement, Reveal,
    Section, SectionContent, SetPageDocument, SetPresenter, SetSnapshot,
    SourceEntry, SourceMetadataPair, SourceTier, Sources, Span, Stage, Text,
    TieredSource, Token, TokenStyle, Tone, UnreadLines, WebAddress,
};
use corpus::set::SetDeclaration;
use http_body_util::BodyExt;
use serde_json::{json, Value};
use tower::ServiceExt;

mod common;

const REFRESH: &str = "ACCELERATOR_REFRESH_FRONTEND_CONTRACT";
const PROJECT: &str = "<project>";

fn fixture() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../frontend/src/api/testing/server-contract.json")
}

const PINNED_MTIME_MS: i64 = 1_700_000_000_000;

fn write_at(root: &Path, file: &str, content: &str) {
    let path = root.join(file);
    std::fs::create_dir_all(path.parent().unwrap()).unwrap();
    std::fs::write(&path, content).unwrap();
    common::set_mtime_ms(&path, PINNED_MTIME_MS).unwrap();
}

fn pin_every_mtime_under(dir: &Path) {
    for entry in std::fs::read_dir(dir).unwrap() {
        let path = entry.unwrap().path();
        if path.is_dir() {
            pin_every_mtime_under(&path);
        } else {
            common::set_mtime_ms(&path, PINNED_MTIME_MS).unwrap();
        }
    }
}

async fn served(state: &Arc<AppState>, uri: &str) -> Value {
    let res = build_router(state.clone())
        .oneshot(Request::builder().uri(uri).body(Body::empty()).unwrap())
        .await
        .unwrap();
    assert_eq!(res.status(), StatusCode::OK, "{uri}");
    let bytes = res.into_body().collect().await.unwrap().to_bytes();
    serde_json::from_slice(&bytes).unwrap()
}

async fn served_view(state: &Arc<AppState>, set: &str, name: &str) -> Value {
    let set = served(state, set).await;
    let link = set["set"]["views"]
        .as_array()
        .unwrap()
        .iter()
        .find(|link| link["name"] == name)
        .unwrap_or_else(|| panic!("no {name} view in {set}"))
        .clone();
    served(state, link["href"].as_str().unwrap()).await
}

fn document(frontmatter: &str) -> String {
    format!("---\n{frontmatter}\n---\n\nBody.\n")
}

fn citing(document: &str, sources: &str) -> String {
    format!("{document}\n## Sources\n\n{sources}")
}

const RICH: &str = "meta/research/topics/rich";
const UNTRUSTED: &str = "meta/research/topics/untrusted";

fn topic_sets() -> Vec<(String, String)> {
    let rich = |file: &str| format!("{RICH}/{file}");
    let untrusted = |file: &str| format!("{UNTRUSTED}/{file}");
    vec![
        (
            rich("manifest.md"),
            document(
                "kind: manifest\ntitle: Rich topic\nstatus: researching\n\
                 primary: synthesis.md\nround_count: 2",
            ),
        ),
        (
            rich("brief.md"),
            document("kind: brief\nsource_profiles: [web, openalex]"),
        ),
        (
            rich("outline.md"),
            "---\nkind: outline\n---\n\n## Round 1\n\
             - [x] How do agents plan? — profiles: web, openalex\n\
             ## Round 2\n- [ ] How do agents plan? — profiles: web\n"
                .to_owned(),
        ),
        (
            rich("findings/01-how-do-agents-plan-web.md"),
            citing(
                &document(
                    "kind: finding\nquestion: How do agents plan?\n\
                     source_profile: web\nround: 1\ndepth: 2\n\
                     date: \"2026-05-05T10:00:00+00:00\"",
                ),
                "- [Planning survey](https://a.example/survey) — tier-1 — \
                 Journal of Agents\n  - doi: 10.1/survey\n\
                 - [Agent blog](https://blog.example/post) — tier-3 \
                 (retracted; also tier-2) — Example Blog\n\
                 - [Withdrawn preprint](http://b.example/preprint) — tier-2 \
                 (withdrawn)\nSee also the framework docs.\n\
                 - [Untiered notes](https://c.example/notes) — tier-4 — \
                 c.example\n",
            ),
        ),
        (
            rich("findings/01-how-do-agents-plan-web.levels/1.md"),
            document(
                "kind: level-note\nquestion: What is a plan?\n\
                 follow_ups: [How deep do plans go?]",
            ),
        ),
        (
            rich("findings/01-how-do-agents-plan-web.levels/1-1.md"),
            document("kind: level-note\nquestion: Who plans?"),
        ),
        (
            rich("synthesis.md"),
            document("kind: synthesis\nrounds_covered: 1"),
        ),
        (
            rich("reports/how-do-agents-plan.md"),
            citing(
                &document(
                    "kind: report\nquestion: How do agents plan?\n\
                     coverage: partial\nrounds_covered: 2",
                ),
                "None found.\n",
            ),
        ),
        (rich("findings/02-stray-web.md"), document("kind: bogus")),
        (
            untrusted("manifest.md"),
            "---\nkind: manifest\nstatus: researching\n\nBody.\n".to_owned(),
        ),
        (untrusted("brief.md"), document("kind: brief")),
        (
            untrusted("outline.md"),
            "---\nkind: outline\n---\n\n## Round 1\n- [ ] A? — profiles: web\n"
                .to_owned(),
        ),
        (
            untrusted("findings/01-a-web.md"),
            citing(
                &document(
                    "kind: finding\nquestion: A?\nsource_profile: web\n\
                     round: 1",
                ),
                "- [x](javascript:void0) — tier-2 — v\n\
                 - [y](data:text/html,x) — tier-2 — v\n",
            ),
        ),
    ]
}

fn text(spans: &[Span]) -> Text {
    Text(spans.to_vec())
}

fn plain(text: &str) -> Span {
    Span::Plain(text.to_owned())
}

fn link(href: &str, text: &str) -> Link {
    Link {
        href: href.to_owned(),
        text: text.to_owned(),
    }
}

fn every_mark() -> Vec<Mark> {
    let tones = [
        Tone::Neutral,
        Tone::Quiet,
        Tone::Strong,
        Tone::Accent,
        Tone::Green,
        Tone::Amber,
        Tone::Red,
    ]
    .into_iter()
    .chain(Stage::ALL.map(Tone::Stage));
    let pips = [None, Some(Pip::Filled), Some(Pip::Hollow), Some(Pip::Faded)];
    tones
        .zip(pips.into_iter().cycle())
        .map(|(tone, pip)| Mark {
            pip,
            detail: Some("detail".to_owned()),
            href: Some("entries/monday.md".to_owned()),
            ..Mark::new(tone, tone.name())
        })
        .collect()
}

fn unreadable(path: &str, tone: NoticeTone) -> MemberPresentation {
    MemberPresentation {
        path: path.to_owned(),
        title: None,
        marks: Vec::new(),
        notes: Vec::new(),
        body: MemberBody {
            replacements: Vec::new(),
            unreadable: Some(Notice {
                tone,
                title: None,
                body: text(&[plain("could not be read")]),
                link: None,
            }),
        },
    }
}

fn cites(path: &str, sources: Sources) -> MemberPresentation {
    MemberPresentation {
        path: path.to_owned(),
        title: None,
        marks: Vec::new(),
        notes: Vec::new(),
        body: MemberBody {
            replacements: vec![Replacement {
                first_line: 5,
                last_line: 9,
                block: Block::Sources(sources),
            }],
            unreadable: None,
        },
    }
}

fn every_source_element() -> Sources {
    let tiered = SourceEntry {
        title: "A survey".to_owned(),
        url: WebAddress::parse("https://a.example/survey"),
        tier: SourceTier::Tiered(Box::new(TieredSource {
            base: Mark {
                pip: Some(Pip::Faded),
                detail: Some("unvetted".to_owned()),
                ..Mark::new(Tone::Quiet, "tier-3")
            },
            retracted: Some(Mark::new(Tone::Red, "retracted")),
            withdrawn: Some(Mark::new(Tone::Red, "withdrawn")),
            also: vec![
                Mark::new(Tone::Quiet, "also tier-2"),
                Mark::new(Tone::Quiet, "also tier-1"),
            ],
        })),
        venue: Some("a.example".to_owned()),
        metadata: vec![SourceMetadataPair {
            key: "doi".to_owned(),
            value: "10.1/x".to_owned(),
        }],
    };
    let rejected = SourceEntry {
        title: "An odd source".to_owned(),
        url: None,
        tier: SourceTier::Rejected(RejectedTier {
            label: "unrecognised tier".to_owned(),
            text: "tier-4".to_owned(),
        }),
        venue: None,
        metadata: Vec::new(),
    };
    Sources {
        heading: "Sources".to_owned(),
        entries: vec![tiered, rejected],
        empty_state: None,
        unread: Some(UnreadLines {
            summary: "1 line in this section could not be read".to_owned(),
            lines: vec!["  - doi: 10.1/y".to_owned()],
        }),
        link_opens_in_new_tab: "opens in a new tab".to_owned(),
    }
}

fn no_sources_found() -> Sources {
    Sources {
        heading: "Sources".to_owned(),
        entries: Vec::new(),
        empty_state: Some("No sources found.".to_owned()),
        unread: None,
        link_opens_in_new_tab: "opens in a new tab".to_owned(),
    }
}

/// Presents a journal as a document holding every element, span kind,
/// tone, pip, style, reveal and notice tone, including the ones the topic
/// page never emits.
struct Showcase;

impl SetPresenter for Showcase {
    fn declaration(&self) -> &'static SetDeclaration {
        &JOURNAL
    }

    fn name(&self) -> &'static str {
        "showcase"
    }

    fn bodies_needed(&self, _set: &SetSnapshot) -> Vec<String> {
        Vec::new()
    }

    fn present(&self, set: &SetSnapshot, _bodies: &Bodies) -> SetPageDocument {
        let every_span = text(&[
            plain("plain "),
            Span::Code("code".to_owned()),
            Span::Link(link("entries/monday.md", "a link")),
        ]);
        let child = Entry {
            label: Some(text(&[plain("Child")])),
            tag: Some("1".to_owned()),
            details: Some(Details {
                heading: "follow-ups".to_owned(),
                items: vec![every_span.clone()],
            }),
            ..Entry::link("entries/monday.md")
        };
        let parent = Entry {
            label: Some(every_span.clone()),
            path: Some("entries/monday.md".to_owned()),
            tag: Some("P".to_owned()),
            tokens: [TokenStyle::Emphasis, TokenStyle::Muted, TokenStyle::Mono]
                .map(|style| Token {
                    style,
                    text: style.name().to_owned(),
                })
                .to_vec(),
            marks: every_mark(),
            notes: vec![every_span.clone()],
            reveal: Reveal::WhileOpen,
            children: vec![child],
            ..Entry::link("entries/monday.md")
        };
        SetPageDocument {
            header: PageHeader {
                title: set.set_id.clone(),
                marks: every_mark(),
                meta: Some(every_span.clone()),
            },
            banner: Some(Notice {
                tone: NoticeTone::Error,
                title: Some("Banner".to_owned()),
                body: every_span.clone(),
                link: Some(link("journal.md", "Open journal.md")),
            }),
            default_member: Some("entries/monday.md".to_owned()),
            sections: vec![
                Section {
                    title: "Groups".to_owned(),
                    count: Some(1),
                    note: Some(every_span.clone()),
                    empty: None,
                    content: SectionContent::Groups(vec![Group {
                        tag: Some("Q1".to_owned()),
                        heading: "Group".to_owned(),
                        subheading: Some("round 1".to_owned()),
                        empty: Some(every_span.clone()),
                        entries: vec![parent],
                    }]),
                },
                Section {
                    title: "Entries".to_owned(),
                    count: None,
                    note: None,
                    empty: Some(EmptyState {
                        title: "Nothing yet".to_owned(),
                        body: every_span.clone(),
                    }),
                    content: SectionContent::Entries(vec![Entry {
                        label: Some(text(&[plain("A note")])),
                        ..Entry::note(vec![every_span.clone()])
                    }]),
                },
            ],
            members: vec![
                MemberPresentation {
                    path: "entries/monday.md".to_owned(),
                    title: Some("Monday".to_owned()),
                    marks: every_mark(),
                    notes: vec![every_span.clone()],
                    body: MemberBody {
                        replacements: vec![Replacement {
                            first_line: 4,
                            last_line: 6,
                            block: Block::Checklist(Checklist {
                                summary: Some(every_span.clone()),
                                groups: vec![
                                    ChecklistGroup {
                                        heading: None,
                                        items: Vec::new(),
                                    },
                                    ChecklistGroup {
                                        heading: Some("Round 1".to_owned()),
                                        items: vec![ChecklistItem {
                                            checked: true,
                                            tag: Some("Q1".to_owned()),
                                            text: every_span.clone(),
                                            meta: vec![every_span],
                                            chips: every_mark(),
                                        }],
                                    },
                                ],
                            }),
                        }],
                        unreadable: None,
                    },
                },
                unreadable("entries/tuesday.md", NoticeTone::Neutral),
                unreadable("entries/wednesday.md", NoticeTone::Warn),
                cites("entries/thursday.md", every_source_element()),
                cites("entries/friday.md", no_sources_found()),
            ],
        }
    }
}

async fn every_element(root: &Path) -> Value {
    write_at(
        root,
        &format!("{JOURNALS_DIR}/week/journal.md"),
        "---\ntitle: The week\n---\nThe week.\n",
    );
    let mut cfg = journal_cfg(root);
    cfg.set_presenters = Some(vec![Arc::new(Showcase)]);
    let state = AppState::build(cfg, Arc::new(Activity::new()))
        .await
        .unwrap();
    served_view(&state, "/api/sets/journals/week", "showcase").await
}

#[tokio::test]
async fn the_frontend_contract_fixture_matches_what_the_server_serves() {
    let tmp = tempfile::tempdir().unwrap();
    let root = tmp.path().canonicalize().unwrap();
    let mut cfg = common::seeded_cfg(&root);
    cfg.doc_paths
        .insert("research_topics".into(), root.join("meta/research/topics"));
    for (file, content) in [
        (
            "meta/research/topics/s/manifest.md",
            "---\nid: \"s\"\ntitle: Topic\n---\nThe manifest.\n",
        ),
        (
            "meta/research/topics/s/brief.md",
            "---\ntitle: Brief\n---\nThe brief.\n",
        ),
        (
            "meta/research/design-inventories/i/inventory.md",
            "---\nid: \"i\"\ntitle: Inventory\n---\nThe inventory.\n",
        ),
        ("meta/research/design-inventories/i/screenshots/a.png", "a"),
    ] {
        write_at(&root, file, content);
    }
    for (file, content) in topic_sets() {
        write_at(&root, &file, &content);
    }
    pin_every_mtime_under(&root);
    let state = AppState::build(cfg, Arc::new(Activity::new()))
        .await
        .unwrap();
    std::fs::remove_file(root.join(UNTRUSTED).join("outline.md")).unwrap();
    let showcase = tempfile::tempdir().unwrap();

    let served = json!({
        "documentSet": served(&state, "/api/sets/topic-research/s").await,
        "assetSet": served(&state, "/api/sets/design-inventories/i").await,
        "types": served(&state, "/api/types").await,
        "libraryStructure": served(&state, "/api/library/structure").await,
        "search": served(&state, "/api/search?q=topic").await,
        "topicPage": served_view(
            &state,
            "/api/sets/topic-research/rich",
            "topic",
        )
        .await,
        "untrustedTopicPage": served_view(
            &state,
            "/api/sets/topic-research/untrusted",
            "topic",
        )
        .await,
        "everyElement": every_element(
            &showcase.path().canonicalize().unwrap(),
        )
        .await,
    });
    let rendered = serde_json::to_string_pretty(&served)
        .unwrap()
        .replace(&root.display().to_string(), PROJECT)
        + "\n";

    if std::env::var_os(REFRESH).is_some() {
        std::fs::write(fixture(), &rendered).unwrap();
    }
    let pinned: Value = std::fs::read_to_string(fixture())
        .ok()
        .and_then(|text| serde_json::from_str(&text).ok())
        .unwrap_or(Value::Null);
    assert!(
        pinned == serde_json::from_str::<Value>(&rendered).unwrap(),
        "{} no longer matches what the server serves; rerun with {REFRESH}=1 \
         and update the frontend types if they changed",
        fixture().display()
    );
}
