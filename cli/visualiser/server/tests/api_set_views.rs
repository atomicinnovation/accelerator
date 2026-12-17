//! A set's views, served for a set type and presenter only the tests
//! declare: the route knows no set type, and hands a presenter the set as
//! the index holds it and the bodies it asks for, read when it asks.

use std::path::Path;

use accelerator_visualiser::config::Config;
use axum::http::StatusCode;
use common::{
    catalogue_with_only_sets, fetch_set, get_json, journal_cfg, rescan,
    state_for, write_files, DigestPresenter, JOURNAL, JOURNALS, JOURNALS_DIR,
    NOT_A_MEMBER,
};
use corpus::set::{Presentation, SetDeclaration, SetShape};
use corpus::DocTypeKey;
use serde_json::{json, Value};

mod common;

const VIEW: &str = "/api/sets/journals/week/views/digest";

fn in_journal(journal: &str, file: &str) -> String {
    format!("{JOURNALS_DIR}/{journal}/{file}")
}

fn write_journal(root: &Path, journal: &str, files: &[(&str, &str)]) {
    let files: Vec<(String, &str)> = files
        .iter()
        .map(|(file, content)| (in_journal(journal, file), *content))
        .collect();
    let files: Vec<(&str, &str)> =
        files.iter().map(|(f, c)| (f.as_str(), *c)).collect();
    write_files(root, &files);
}

fn week(root: &Path) {
    write_journal(
        root,
        "week",
        &[
            ("journal.md", "---\ntitle: The week\n---\nThe week.\n"),
            (
                "entries/monday.md",
                "---\ntitle: Monday\n---\nMONDAY-BODY-MARKER\n",
            ),
            (
                "entries/tuesday.md",
                "---\ntitle: Tuesday\n---\nTUESDAY-BODY-MARKER\n",
            ),
            ("img/a.png", "png"),
        ],
    );
}

fn handed_over(document: &Value) -> Vec<(String, String)> {
    document["sections"][0]["entries"]
        .as_array()
        .unwrap()
        .iter()
        .map(|entry| {
            (
                entry["label"][0]["text"].as_str().unwrap().to_owned(),
                entry["marks"][0]["text"].as_str().unwrap().to_owned(),
            )
        })
        .collect()
}

fn handed(path: &str, how: &str) -> (String, String) {
    (path.to_owned(), how.to_owned())
}

fn bodies_entry(path: &str, how: &str) -> Value {
    json!({
        "href": null,
        "label": [{ "kind": "plain", "text": path }],
        "path": null,
        "tag": null,
        "tokens": [],
        "marks": [{
            "tone": "neutral",
            "pip": null,
            "text": how,
            "detail": null,
            "href": null,
        }],
        "notes": [],
        "details": null,
        "reveal": "always",
        "children": [],
    })
}

#[tokio::test]
async fn the_set_response_links_a_set_to_its_view() {
    let tmp = tempfile::tempdir().unwrap();
    week(tmp.path());
    write_journal(
        tmp.path(),
        "odd name %41",
        &[("journal.md", "---\ntitle: Odd\n---\n")],
    );
    let state = state_for(journal_cfg(tmp.path())).await;

    let set = fetch_set(&state, "/api/sets/journals/odd%20name%20%2541").await;

    assert_eq!(
        set["set"]["views"],
        json!([{
            "name": "digest",
            "href": "/api/sets/journals/odd%20name%20%2541/views/digest",
        }])
    );
    let view =
        fetch_set(&state, set["set"]["views"][0]["href"].as_str().unwrap())
            .await;
    assert_eq!(view["header"]["title"], "odd name %41");
}

#[tokio::test]
async fn a_set_view_serves_the_presenters_document() {
    let tmp = tempfile::tempdir().unwrap();
    week(tmp.path());
    let state = state_for(journal_cfg(tmp.path())).await;

    let view = fetch_set(&state, VIEW).await;

    assert_eq!(
        view,
        json!({
            "header": { "title": "week", "marks": [], "meta": null },
            "banner": null,
            "defaultMember": null,
            "sections": [{
                "title": "Bodies",
                "count": null,
                "note": null,
                "empty": null,
                "groups": null,
                "entries": [
                    bodies_entry("entries/monday.md", "read"),
                    bodies_entry("entries/tuesday.md", "read"),
                    bodies_entry(NOT_A_MEMBER, "not handed over"),
                ],
            }],
            "members": [],
        })
    );
}

#[tokio::test]
async fn a_body_the_presenter_needs_is_read_after_the_snapshot() {
    let tmp = tempfile::tempdir().unwrap();
    week(tmp.path());
    let state = state_for(journal_cfg(tmp.path())).await;

    std::fs::remove_file(
        tmp.path().join(in_journal("week", "entries/monday.md")),
    )
    .unwrap();
    let view = fetch_set(&state, VIEW).await;

    assert_eq!(
        handed_over(&view),
        [
            handed("entries/monday.md", "unreadable"),
            handed("entries/tuesday.md", "read"),
            handed(NOT_A_MEMBER, "not handed over"),
        ]
    );
}

#[tokio::test]
async fn no_member_body_appears_in_a_set_view() {
    let tmp = tempfile::tempdir().unwrap();
    week(tmp.path());
    let state = state_for(journal_cfg(tmp.path())).await;

    let view = fetch_set(&state, VIEW).await.to_string();

    assert!(!view.contains("BODY-MARKER"), "{view}");
}

#[tokio::test]
async fn a_body_that_is_not_utf_8_is_handed_over_unreadable() {
    let tmp = tempfile::tempdir().unwrap();
    week(tmp.path());
    std::fs::write(
        tmp.path().join(in_journal("week", "entries/tuesday.md")),
        b"---\ntitle: Tuesday\n---\n\xff\xfe\n",
    )
    .unwrap();
    let state = state_for(journal_cfg(tmp.path())).await;

    let view = fetch_set(&state, VIEW).await;

    assert_eq!(
        handed_over(&view),
        [
            handed("entries/monday.md", "read"),
            handed("entries/tuesday.md", "unreadable"),
            handed(NOT_A_MEMBER, "not handed over"),
        ]
    );
}

#[tokio::test]
async fn a_change_on_disk_shows_in_the_next_request() {
    let tmp = tempfile::tempdir().unwrap();
    week(tmp.path());
    let state = state_for(journal_cfg(tmp.path())).await;
    fetch_set(&state, VIEW).await;

    write_journal(
        tmp.path(),
        "week",
        &[("entries/wednesday.md", "---\ntitle: Wednesday\n---\n")],
    );
    rescan(&state).await;
    let view = fetch_set(&state, VIEW).await;

    assert_eq!(
        handed_over(&view),
        [
            handed("entries/monday.md", "read"),
            handed("entries/tuesday.md", "read"),
            handed("entries/wednesday.md", "read"),
            handed(NOT_A_MEMBER, "not handed over"),
        ]
    );
}

#[tokio::test]
async fn an_unknown_type_is_a_bad_request() {
    let tmp = tempfile::tempdir().unwrap();
    week(tmp.path());
    let state = state_for(journal_cfg(tmp.path())).await;

    let (status, body) =
        get_json(&state, "/api/sets/no-such-type/week/views/digest").await;

    assert_eq!(status, StatusCode::BAD_REQUEST);
    assert_eq!(body, json!({ "error": "no-such-type" }));
}

#[tokio::test]
async fn a_type_that_is_not_a_set_type_is_not_found() {
    let tmp = tempfile::tempdir().unwrap();
    let state = state_for(journal_cfg(tmp.path())).await;

    let (status, body) =
        get_json(&state, "/api/sets/plans/2026-04-18-foo/views/digest").await;

    assert_eq!(status, StatusCode::NOT_FOUND);
    assert_eq!(body, json!({ "error": "2026-04-18-foo" }));
}

#[tokio::test]
async fn an_unknown_set_or_view_is_not_found() {
    let tmp = tempfile::tempdir().unwrap();
    week(tmp.path());
    let state = state_for(journal_cfg(tmp.path())).await;

    let (unknown_set, unknown_set_body) =
        get_json(&state, "/api/sets/journals/month/views/digest").await;
    let (unknown_view, unknown_view_body) =
        get_json(&state, "/api/sets/journals/week/views/summary").await;

    assert_eq!(unknown_set, StatusCode::NOT_FOUND);
    assert_eq!(unknown_set_body, json!({ "error": "month" }));
    assert_eq!(unknown_view, StatusCode::NOT_FOUND);
    assert_eq!(
        unknown_view_body,
        json!({ "error": "journals has no view summary" })
    );
}

static ANOTHER_JOURNAL: SetDeclaration = SetDeclaration {
    shape: SetShape {
        root: "journal.md",
        member_slots: JOURNAL.shape.member_slots,
    },
    presentation: Presentation::SetPage,
    status_ramp: None,
};

#[tokio::test]
async fn a_catalogue_without_the_presenters_set_type_finds_no_view() {
    let tmp = tempfile::tempdir().unwrap();
    week(tmp.path());
    let cfg = Config {
        doc_types: Some(catalogue_with_only_sets(
            &[&JOURNALS],
            &declarations::set_declarations()
                .iter()
                .copied()
                .chain([(DocTypeKey::declared(&JOURNALS), &ANOTHER_JOURNAL)])
                .collect::<Vec<_>>(),
        )),
        set_presenters: Some(vec![std::sync::Arc::new(DigestPresenter)]),
        ..journal_cfg(tmp.path())
    };
    let state = state_for(cfg).await;

    let set = fetch_set(&state, "/api/sets/journals/week").await;
    let (status, _) = get_json(&state, VIEW).await;

    assert_eq!(set["set"]["views"], json!([]));
    assert_eq!(status, StatusCode::NOT_FOUND);
}
