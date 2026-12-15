//! Topic research's `topic` view served end to end, through the presenters
//! the views assembly hands the server and sets on disk: the topic page as
//! the approved export lays it out, and nothing of the topic reading.

use std::path::Path;
use std::sync::Arc;

use accelerator_visualiser::config::Config;
use accelerator_visualiser::server::AppState;
use common::{fetch_set, seeded_cfg, state_for, write_files};
use serde_json::{json, Map, Value};

mod common;

const TOPICS: &str = "meta/research/topics";
const SET_ID: &str = "llm-agent-planning";
const PLAN_WEB: &str = "findings/01-how-do-agents-plan-web.md";
const PLAN_OPENALEX: &str = "findings/01-how-do-agents-plan-openalex.md";
const TOOLS_WEB: &str = "findings/02-which-tools-web.md";
const REPORT: &str = "reports/how-do-agents-plan.md";

fn topic_cfg(tmp: &Path) -> Config {
    let mut cfg = seeded_cfg(tmp);
    cfg.doc_paths
        .insert("research_topics".into(), tmp.join(TOPICS));
    cfg
}

fn document(frontmatter: &str) -> String {
    format!("---\n{frontmatter}\n---\n\nBody.\n")
}

fn finding(question: &str, profile: &str, round: u32) -> String {
    document(&format!(
        "kind: finding\nquestion: \"{question}\"\n\
         source_profile: {profile}\nround: {round}"
    ))
}

fn criterion_one() -> Vec<(&'static str, String)> {
    vec![
        (
            "manifest.md",
            document(
                "kind: manifest\ntitle: LLM agent planning\n\
                 status: researching\nprimary: synthesis.md\nround_count: 2",
            ),
        ),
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

fn in_set(file: &str) -> String {
    format!("{TOPICS}/{SET_ID}/{file}")
}

fn plant(root: &Path, files: &[(&str, String)]) {
    let files: Vec<(String, &str)> = files
        .iter()
        .map(|(file, content)| (in_set(file), content.as_str()))
        .collect();
    let files: Vec<(&str, &str)> =
        files.iter().map(|(f, c)| (f.as_str(), *c)).collect();
    write_files(root, &files);
}

async fn served_topic_page(state: &Arc<AppState>) -> Value {
    let set =
        fetch_set(state, &format!("/api/sets/topic-research/{SET_ID}")).await;
    let views = set["set"]["views"].as_array().unwrap();
    assert_eq!(views.len(), 1, "{views:?}");
    assert_eq!(views[0]["name"], "topic");
    fetch_set(state, views[0]["href"].as_str().unwrap()).await
}

async fn topic_page_of(files: &[(&str, String)]) -> Value {
    let tmp = tempfile::tempdir().unwrap();
    plant(tmp.path(), files);
    let state = state_for(topic_cfg(tmp.path())).await;
    served_topic_page(&state).await
}

fn plain(text: &str) -> Value {
    json!([{ "plain": text }])
}

fn at_path(path: &str, rest: &str) -> Value {
    json!([{ "code": path }, { "plain": rest }])
}

fn mark(tone: &str, text: &str) -> Value {
    json!({
        "tone": tone, "pip": null, "text": text, "detail": null, "href": null,
    })
}

fn split(tone: &str, text: &str, detail: &str) -> Value {
    json!({
        "tone": tone, "pip": null, "text": text, "detail": detail,
        "href": null,
    })
}

fn chip(
    tone: &str,
    pip: &str,
    profile: &str,
    state: &str,
    href: Value,
) -> Value {
    json!({
        "tone": tone, "pip": pip, "text": profile, "detail": state,
        "href": href,
    })
}

fn token(style: &str, text: &str) -> Value {
    json!({ "style": style, "text": text })
}

fn with(defaults: Value, fields: Value) -> Value {
    let mut merged: Map<String, Value> = defaults.as_object().unwrap().clone();
    merged.extend(fields.as_object().unwrap().clone());
    Value::Object(merged)
}

fn entry(fields: Value) -> Value {
    with(
        json!({
            "href": null, "label": null, "path": null, "tag": null,
            "tokens": [], "marks": [], "notes": [], "details": null,
            "reveal": "always", "children": [],
        }),
        fields,
    )
}

fn labelled(label: &str, path: &str) -> Value {
    entry(json!({ "href": path, "label": plain(label), "path": path }))
}

fn finding_entry(path: &str, tokens: Value) -> Value {
    entry(json!({ "href": path, "tokens": tokens, "reveal": "while-open" }))
}

fn finding_tokens(profile: &str, depth: u32) -> Value {
    json!([
        token("emphasis", profile),
        token("muted", &format!("depth {depth}")),
        token("muted", "round 1"),
    ])
}

fn section(title: &str, count: Value, fields: Value) -> Value {
    with(
        json!({
            "title": title, "count": count, "note": null, "empty": null,
            "groups": null, "entries": null,
        }),
        fields,
    )
}

fn member(path: &str, title: &str, marks: Value) -> Value {
    json!({
        "path": path,
        "title": title,
        "marks": marks,
        "notes": [],
        "body": { "replacements": [], "unreadable": null },
    })
}

fn stale_behind() -> Value {
    split("amber", "stale", "covers 1 of 2 rounds")
}

#[tokio::test]
async fn a_reopened_set_mid_round_serves_its_topic_page() {
    let page = topic_page_of(&criterion_one()).await;

    let researched = |profile: &str, href: &str| {
        chip("accent", "filled", profile, "researched", json!(href))
    };
    let outstanding = |profile: &str| {
        chip("neutral", "hollow", profile, "outstanding", Value::Null)
    };
    let reopened_note = plain("may be out of date: the set has been reopened");
    assert_eq!(
        page,
        json!({
            "header": {
                "title": "LLM agent planning",
                "marks": [
                    mark("stage-3", "Researching"),
                    mark("strong", "reopened"),
                ],
                "meta": plain("2 rounds · 3 findings"),
            },
            "banner": null,
            "defaultMember": "synthesis.md",
            "sections": [
                section("Set", Value::Null, json!({ "entries": [
                    labelled("Manifest", "manifest.md"),
                    labelled("Brief", "brief.md"),
                    labelled("Outline", "outline.md"),
                    with(
                        labelled("Synthesis", "synthesis.md"),
                        json!({ "marks": [stale_behind()] }),
                    ),
                ]})),
                section("Findings", json!(3), json!({ "groups": [
                    {
                        "tag": "Q1",
                        "heading": "How do agents plan?",
                        "subheading": "round 1",
                        "empty": null,
                        "entries": [
                            finding_entry(
                                PLAN_OPENALEX,
                                finding_tokens("openalex", 1),
                            ),
                            finding_entry(PLAN_WEB, finding_tokens("web", 2)),
                        ],
                    },
                    {
                        "tag": "Q2",
                        "heading": "How do agents recover?",
                        "subheading": "round 1",
                        "empty": plain("not yet researched"),
                        "entries": [],
                    },
                ]})),
                section("Unmatched findings", json!(1), json!({
                    "note": plain("question not in the outline"),
                    "entries": [with(
                        finding_entry(TOOLS_WEB, finding_tokens("web", 1)),
                        json!({ "label": plain("Which tools?") }),
                    )],
                })),
                section("Reports", json!(1), json!({ "entries": [entry(json!({
                    "href": REPORT,
                    "label": plain("How do agents plan?"),
                    "marks": [mark("green", "answered"), stale_behind()],
                    "notes": [reopened_note],
                }))]})),
            ],
            "members": [
                member("brief.md", "brief.md", json!([
                    mark("neutral", "brief"),
                ])),
                member(
                    PLAN_OPENALEX,
                    "01-how-do-agents-plan-openalex.md",
                    json!([mark("neutral", "finding")]),
                ),
                member(
                    PLAN_WEB,
                    "01-how-do-agents-plan-web.md",
                    json!([mark("neutral", "finding")]),
                ),
                member(
                    TOOLS_WEB,
                    "02-which-tools-web.md",
                    json!([mark("neutral", "finding")]),
                ),
                member("manifest.md", "LLM agent planning", json!([
                    mark("neutral", "manifest"),
                    mark("stage-3", "Researching"),
                ])),
                with(
                    member("outline.md", "outline.md", json!([
                        mark("neutral", "outline"),
                    ])),
                    json!({ "body": {
                        "replacements": [{
                            "firstLine": 5,
                            "lastLine": 7,
                            "block": { "checklist": {
                                "summary": plain(
                                    "1 round · 2 outline items · \
                                     2 of 4 pairs researched"
                                ),
                                "groups": [{
                                    "heading": "Round 1",
                                    "items": [
                                        {
                                            "checked": true,
                                            "tag": "Q1",
                                            "text": plain(
                                                "How do agents plan?"
                                            ),
                                            "meta": [],
                                            "chips": [
                                                researched("web", PLAN_WEB),
                                                researched(
                                                    "openalex",
                                                    PLAN_OPENALEX,
                                                ),
                                            ],
                                        },
                                        {
                                            "checked": false,
                                            "tag": "Q2",
                                            "text": plain(
                                                "How do agents recover?"
                                            ),
                                            "meta": [],
                                            "chips": [
                                                outstanding("web"),
                                                outstanding("openalex"),
                                            ],
                                        },
                                    ],
                                }],
                            }},
                        }],
                        "unreadable": null,
                    }}),
                ),
                with(
                    member(REPORT, "how-do-agents-plan.md", json!([
                        mark("neutral", "report"),
                        mark("green", "answered"),
                        stale_behind(),
                    ])),
                    json!({ "notes": [plain(
                        "may be out of date: the set has been reopened"
                    )] }),
                ),
                member("synthesis.md", "synthesis.md", json!([
                    mark("neutral", "synthesis"),
                    stale_behind(),
                ])),
            ],
        })
    );
}

#[tokio::test]
async fn an_untrusted_manifest_with_an_unreadable_outline_serves_its_banner() {
    let mut files = criterion_one();
    files[0].1 = "---\nkind: manifest\nstatus: researching\n\nBody.\n".into();
    let tmp = tempfile::tempdir().unwrap();
    plant(tmp.path(), &files);
    let state = state_for(topic_cfg(tmp.path())).await;
    std::fs::remove_file(tmp.path().join(in_set("outline.md"))).unwrap();

    let page = served_topic_page(&state).await;

    let unreadable = at_path(
        "outline.md",
        " could not be read, so no finding can be matched to a question",
    );
    let unmatched = |path: &str, question: &str, profile: &str, depth| {
        with(
            finding_entry(path, finding_tokens(profile, depth)),
            json!({ "label": plain(question) }),
        )
    };
    assert_eq!(
        page,
        json!({
            "header": {
                "title": SET_ID,
                "marks": [mark("red", "set error in manifest.md")],
                "meta": null,
            },
            "banner": {
                "tone": "error",
                "title": "Set manifest unreadable",
                "body": plain(
                    "manifest.md has frontmatter that could not be parsed, \
                     so this set has no status. Every member is still \
                     listed."
                ),
                "link": { "href": "manifest.md", "text": "Open manifest.md" },
            },
            "defaultMember": "brief.md",
            "sections": [
                section("Set", Value::Null, json!({ "entries": [
                    labelled("Manifest", "manifest.md"),
                    labelled("Brief", "brief.md"),
                    labelled("Outline", "outline.md"),
                    entry(json!({ "notes": [unreadable.clone()] })),
                    labelled("Synthesis", "synthesis.md"),
                ]})),
                section("Findings", json!(3), json!({ "groups": [] })),
                section("Unmatched findings", json!(3), json!({
                    "note": plain("question not in the outline"),
                    "entries": [
                        unmatched(
                            PLAN_OPENALEX,
                            "How do agents plan?",
                            "openalex",
                            1,
                        ),
                        unmatched(PLAN_WEB, "How do agents plan?", "web", 2),
                        unmatched(TOOLS_WEB, "Which tools?", "web", 1),
                    ],
                })),
                section("Reports", json!(1), json!({ "entries": [entry(json!({
                    "href": REPORT,
                    "label": plain("How do agents plan?"),
                    "marks": [mark("green", "answered")],
                }))]})),
            ],
            "members": [
                member("brief.md", "brief.md", json!([
                    mark("neutral", "brief"),
                ])),
                member(
                    PLAN_OPENALEX,
                    "01-how-do-agents-plan-openalex.md",
                    json!([mark("neutral", "finding")]),
                ),
                member(
                    PLAN_WEB,
                    "01-how-do-agents-plan-web.md",
                    json!([mark("neutral", "finding")]),
                ),
                member(
                    TOOLS_WEB,
                    "02-which-tools-web.md",
                    json!([mark("neutral", "finding")]),
                ),
                member("manifest.md", "manifest.md", json!([
                    mark("neutral", "manifest"),
                ])),
                with(
                    member("outline.md", "outline.md", json!([
                        mark("neutral", "outline"),
                    ])),
                    json!({ "body": {
                        "replacements": [],
                        "unreadable": {
                            "tone": "neutral",
                            "title": null,
                            "body": unreadable,
                            "link": null,
                        },
                    }}),
                ),
                member(REPORT, "how-do-agents-plan.md", json!([
                    mark("neutral", "report"),
                    mark("green", "answered"),
                ])),
                member("synthesis.md", "synthesis.md", json!([
                    mark("neutral", "synthesis"),
                ])),
            ],
        })
    );
}

fn well_placed() -> Vec<(&'static str, String)> {
    vec![
        (
            "manifest.md",
            document(
                "kind: manifest\ntitle: LLM agent planning\n\
                 status: researching\nprimary: brief.md\nround_count: 1",
            ),
        ),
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

fn section_titled<'p>(page: &'p Value, title: &str) -> &'p Value {
    page["sections"]
        .as_array()
        .unwrap()
        .iter()
        .find(|section| section["title"] == title)
        .unwrap_or_else(|| panic!("no {title} section in {page}"))
}

fn member_paths(set: &Value) -> Vec<String> {
    set["members"]
        .as_array()
        .unwrap()
        .iter()
        .map(|member| member["setRelativePath"].as_str().unwrap().to_owned())
        .collect()
}

#[tokio::test]
async fn the_nine_unrecognised_members_are_served_with_their_reasons() {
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
    let tmp = tempfile::tempdir().unwrap();
    plant(tmp.path(), &files);
    let state = state_for(topic_cfg(tmp.path())).await;

    let set =
        fetch_set(&state, &format!("/api/sets/topic-research/{SET_ID}")).await;
    let mut planted: Vec<&str> = files
        .iter()
        .map(|(path, _)| *path)
        .filter(|path| *path != "manifest.md")
        .collect();
    planted.sort_unstable();
    assert_eq!(member_paths(&set), planted);
    let page = served_topic_page(&state).await;

    let listed = |path: &str, reason: &str| {
        entry(json!({ "href": path, "path": path, "notes": [plain(reason)] }))
    };
    assert_eq!(
        section_titled(&page, "Unrecognised documents"),
        &section(
            "Unrecognised documents",
            json!(9),
            json!({ "entries": [
                listed("findings/02-bad-web.md", "frontmatter could not be parsed"),
                listed(
                    "findings/03-b-web.md",
                    "kind \u{201c}bogus\u{201d} is not a member kind",
                ),
                listed("findings/04-c-web.md", "no kind declared"),
                listed("findings/05-d-web.md", "no kind declared"),
                listed(
                    "findings/09-gone-web.levels/1.md",
                    "no recognised finding at findings/09-gone-web.md",
                ),
                listed(
                    "findings/m.md",
                    "kind \u{201c}manifest\u{201d} is not a member kind",
                ),
                listed(
                    "findings/n.md",
                    "name not accepted for a level note: expected \
                     <finding>.levels/<lineage>.md",
                ),
                listed("reports/06-e-web.md", "a finding belongs in findings/"),
                listed(
                    "reports/cost.MD",
                    "name not accepted for a report: expected a visible name \
                     ending in lower-case .md, directly in reports/",
                ),
            ]})
        )
    );
}

fn set_entries(page: &Value) -> Vec<Value> {
    section_titled(page, "Set")["entries"]
        .as_array()
        .unwrap()
        .clone()
}

#[tokio::test]
async fn an_outline_with_an_upper_case_extension_is_served_unrecognised() {
    let mut files = criterion_one();
    files[2].0 = "outline.MD";

    let page = topic_page_of(&files).await;

    assert_eq!(
        set_entries(&page)[2],
        entry(json!({ "notes": [at_path(
            "outline.MD",
            " is not recognised (is not named exactly outline.md; rename it \
             to outline.md), so no finding can be matched to a question",
        )] }))
    );
}

#[tokio::test]
async fn an_outline_whose_stem_differs_in_case_is_served_absent() {
    let mut files = criterion_one();
    files[2].0 = "Outline.md";
    let tmp = tempfile::tempdir().unwrap();
    plant(tmp.path(), &files);
    let state = state_for(topic_cfg(tmp.path())).await;

    let set =
        fetch_set(&state, &format!("/api/sets/topic-research/{SET_ID}")).await;
    let page = served_topic_page(&state).await;

    assert!(!member_paths(&set).iter().any(|path| path == "Outline.md"));
    assert_eq!(
        set_entries(&page)[2],
        entry(json!({
            "label": plain("No outline.md"),
            "notes": [plain(
                "Every finding is unmatched. The outline is read only when \
                 named exactly outline.md; rename one named in another \
                 letter case, such as Outline.md, which this page cannot \
                 show."
            )],
        }))
    );
}

#[tokio::test]
async fn the_checklist_replaces_the_lines_api_docs_serves() {
    let mut files = criterion_one();
    files[2].1 = "---\nkind: outline\ntitle: Outline\n---\n\n# Outline\n\n\
                  Prose before the rounds.\n\n## Round 1\n\
                  - [x] How do agents plan? — profiles: web, openalex\n\n\
                  ## Round 2\n- [ ] How do agents recover? — profiles: web\n\n\
                  ## Notes\n\nProse after the rounds.\n"
        .to_owned();
    let tmp = tempfile::tempdir().unwrap();
    plant(tmp.path(), &files);
    let state = state_for(topic_cfg(tmp.path())).await;

    let page = served_topic_page(&state).await;
    let outline = page["members"]
        .as_array()
        .unwrap()
        .iter()
        .find(|member| member["path"] == "outline.md")
        .unwrap();
    let replacement = &outline["body"]["replacements"][0];
    let (status, served) = common::get_text(
        &state,
        &format!("/api/docs/{}", in_set("outline.md")),
    )
    .await;

    assert_eq!(status, axum::http::StatusCode::OK);
    let lines: Vec<&str> = served.lines().collect();
    let line = |key: &str| {
        lines[usize::try_from(replacement[key].as_u64().unwrap()).unwrap() - 1]
    };
    assert_eq!(line("firstLine"), "## Round 1");
    assert_eq!(
        line("lastLine"),
        "- [ ] How do agents recover? — profiles: web"
    );
}
