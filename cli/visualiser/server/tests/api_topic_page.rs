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
    json!([{ "kind": "plain", "text": text }])
}

fn at_path(path: &str, rest: &str) -> Value {
    json!([
        { "kind": "code", "text": path },
        { "kind": "plain", "text": rest },
    ])
}

fn mark(tone: &str, text: &str) -> Value {
    json!({
        "tone": tone, "pip": null, "text": text, "detail": null, "href": null,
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
        "body": { "replacements": [], "unreadable": null, "etag": null },
    })
}

#[tokio::test]
async fn a_reopened_set_mid_round_serves_its_topic_page() {
    let page = topic_page_of(&criterion_one()).await;

    let titles = |items: &Value, key: &str| -> Vec<Value> {
        items
            .as_array()
            .into_iter()
            .flatten()
            .map(|item| item[key].clone())
            .collect()
    };
    assert_eq!(page["header"]["title"], "LLM agent planning");
    assert_eq!(page["defaultMember"], "synthesis.md");
    assert_eq!(
        titles(&page["sections"], "title"),
        ["Set", "Findings", "Unmatched findings", "Reports"]
    );
    assert_eq!(
        titles(&page["members"], "path"),
        [
            "brief.md",
            PLAN_OPENALEX,
            PLAN_WEB,
            TOOLS_WEB,
            "manifest.md",
            "outline.md",
            REPORT,
            "synthesis.md",
        ]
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
                        "etag": null,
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
                    "extension in the wrong case; rename it to cost.md",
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
            " is not read (it is not named exactly outline.md; rename it to \
             outline.md), so no finding can be matched to a question",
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
    let served_etag = common::get_etag(
        &state,
        &format!("/api/docs/{}", in_set("outline.md")),
    )
    .await;
    assert!(served_etag.is_some());
    assert_eq!(outline["body"]["etag"].as_str(), served_etag.as_deref());
    let synthesis = page["members"]
        .as_array()
        .unwrap()
        .iter()
        .find(|member| member["path"] == "synthesis.md")
        .unwrap();
    assert_eq!(synthesis["body"]["etag"], Value::Null);
}

const SECTIONED_FINDING: &str = "---\nkind: finding\nquestion: How do agents \
                                 plan?\nsource_profile: web\nround: 1\n---\n\n\
                                 ## Findings\n\nAgents plan.\n\n## Sources\n\n\
                                 - [Survey](https://a.example/) — tier-1 — \
                                 a.example\n\n## Appendix\n\nMore.\n";

fn served_member<'p>(page: &'p Value, path: &str) -> &'p Value {
    page["members"]
        .as_array()
        .unwrap()
        .iter()
        .find(|member| member["path"] == path)
        .unwrap_or_else(|| panic!("no member {path} in {page}"))
}

async fn sources_against_api_docs(body: String) -> (Value, Value, String) {
    let mut files = criterion_one();
    files[3].1 = body;
    let tmp = tempfile::tempdir().unwrap();
    plant(tmp.path(), &files);
    let state = state_for(topic_cfg(tmp.path())).await;

    let page = served_topic_page(&state).await;
    let finding = served_member(&page, PLAN_WEB).clone();
    let uri = format!("/api/docs/{}", in_set(PLAN_WEB));
    let (status, served) = common::get_text(&state, &uri).await;
    assert_eq!(status, axum::http::StatusCode::OK);
    let served_etag = common::get_etag(&state, &uri).await;
    assert!(served_etag.is_some());
    assert_eq!(finding["body"]["etag"].as_str(), served_etag.as_deref());
    (page, finding, served)
}

fn split_at_replacement(
    finding: &Value,
    served: &str,
) -> (Vec<String>, Vec<String>, Vec<String>) {
    let replacements = finding["body"]["replacements"].as_array().unwrap();
    assert_eq!(replacements.len(), 1, "{replacements:?}");
    let replacement = &replacements[0];
    assert_eq!(replacement["block"]["kind"], "sources");
    let line = |key: &str| {
        usize::try_from(replacement[key].as_u64().unwrap()).unwrap()
    };
    let lines: Vec<String> = served.split('\n').map(str::to_owned).collect();
    (
        lines[..line("firstLine") - 1].to_vec(),
        lines[line("firstLine") - 1..line("lastLine")].to_vec(),
        lines[line("lastLine")..].to_vec(),
    )
}

#[tokio::test]
async fn the_sources_replace_the_lines_api_docs_serves() {
    let (_, finding, served) =
        sources_against_api_docs(SECTIONED_FINDING.to_owned()).await;

    let (before, sources, after) = split_at_replacement(&finding, &served);

    assert!(before.contains(&"## Findings".to_owned()), "{before:?}");
    assert_eq!(
        sources,
        [
            "## Sources",
            "",
            "- [Survey](https://a.example/) — tier-1 — a.example",
        ]
    );
    assert_eq!(after, ["", "## Appendix", "", "More.", ""]);
}

#[tokio::test]
async fn crlf_sources_count_lines_as_api_docs_serves_them() {
    let (_, finding, served) =
        sources_against_api_docs(SECTIONED_FINDING.replace('\n', "\r\n")).await;

    assert!(served.contains("\r\n"));
    let (before, sources, after) = split_at_replacement(&finding, &served);

    assert!(before.contains(&"## Findings\r".to_owned()), "{before:?}");
    assert_eq!(sources.first().map(String::as_str), Some("## Sources\r"));
    assert_eq!(
        sources.last().map(String::as_str),
        Some("- [Survey](https://a.example/) — tier-1 — a.example\r")
    );
    assert_eq!(after.first().map(String::as_str), Some("\r"));
}

#[tokio::test]
async fn a_member_without_replacements_serves_no_etag() {
    let (page, _, _) =
        sources_against_api_docs(SECTIONED_FINDING.to_owned()).await;

    let without_sources = served_member(&page, PLAN_OPENALEX);
    assert_eq!(without_sources["body"]["replacements"], json!([]));
    assert_eq!(without_sources["body"]["etag"], Value::Null);
}

#[tokio::test]
async fn a_set_page_member_s_rejected_tier_and_unread_lines_are_served() {
    let mut files = criterion_one();
    files[3].1 = SECTIONED_FINDING.replace(
        "a.example\n\n## Appendix",
        "a.example\nSome prose.\n\
         - [Odd](https://b.example/) — tier-4 — b.example\n\n## Appendix",
    );

    let page = topic_page_of(&files).await;

    let block =
        &served_member(&page, PLAN_WEB)["body"]["replacements"][0]["block"];
    assert_eq!(
        block["entries"][1],
        json!({
            "title": "Odd",
            "url": "https://b.example/",
            "tier": {
                "kind": "rejected",
                "label": "unrecognised tier",
                "text": "tier-4",
            },
            "venue": "b.example",
            "metadata": [],
        })
    );
    assert_eq!(
        block["unread"],
        json!({
            "summary": "1 line in this section could not be read",
            "lines": ["Some prose."],
        })
    );
    assert_eq!(block["emptyState"], Value::Null);
}

#[tokio::test]
async fn the_decomposition_finding_serves_its_whole_sources_block() {
    let tmp = tempfile::tempdir().unwrap();
    let mut cfg = seeded_cfg(tmp.path());
    cfg.doc_paths.insert(
        "research_topics".into(),
        Path::new(env!("CARGO_MANIFEST_DIR"))
            .join("tests/fixtures/meta/research/topics"),
    );
    let state = state_for(cfg).await;

    let page = served_topic_page(&state).await;

    let finding = served_member(
        &page,
        "findings/01-how-do-llm-agents-decompose-and-plan-multi-step-tasks-\
         web.md",
    );
    let block = &finding["body"]["replacements"][0]["block"];
    assert_eq!(block["kind"], "sources");
    let entries = block["entries"].as_array().unwrap();
    assert_eq!(entries.len(), 7);
    assert_eq!(
        entries
            .iter()
            .filter(|entry| entry["tier"]["kind"] == "rejected")
            .count(),
        1
    );
    assert_eq!(
        block["unread"]["lines"],
        json!(["See also the framework docs.", "### Notes"])
    );
}
