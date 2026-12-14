use std::sync::Arc;

use accelerator_visualiser::activity::Activity;
use accelerator_visualiser::config::{Config, TemplateTiers};
use accelerator_visualiser::server::{build_router, AppState};
use axum::body::Body;
use axum::http::{Request, StatusCode};
use http_body_util::BodyExt;
use std::collections::HashMap;
use tower::ServiceExt;
use work::id_pattern::{IdKey, IdPattern};
use work::id_scheme::IdScheme;

fn build_project_pattern_config(tmp: &std::path::Path) -> Config {
    config_for(
        tmp,
        &[
            (
                "PROJ-0042-foo.md",
                "---\nid: \"PROJ-0042\"\ntitle: Foo Work Item\nstatus: ready\n---\n# body\n",
            ),
            (
                "PROJ-0007-bar.md",
                "---\nid: \"PROJ-0007\"\ntitle: Bar Work Item\nstatus: done\n---\n# body\n",
            ),
            // Mixed-pattern: a bare-numeric file that predates the project
            // prefix and carries NO `id:`. Post-contract, the filename is no
            // longer an identity fallback, so this file resolves to no
            // work-item id (see the dedicated test below).
            (
                "0001-legacy.md",
                "---\ntitle: Legacy Work Item\nstatus: todo\n---\n# body\n",
            ),
        ],
        scheme("{project}-{number:04d}", Some("PROJ")),
    )
}

fn scheme(pattern: &str, key: Option<&str>) -> IdScheme {
    IdScheme::under_any_tracker(
        IdPattern::parse(pattern).unwrap(),
        key.map(|key| IdKey::parse(key).unwrap()),
    )
}

fn config_for(
    tmp: &std::path::Path,
    files: &[(&str, &str)],
    work_item: IdScheme,
) -> Config {
    let work = tmp.join("meta/work");
    std::fs::create_dir_all(&work).unwrap();
    for (name, content) in files {
        let path = work.join(name);
        std::fs::create_dir_all(path.parent().unwrap()).unwrap();
        std::fs::write(path, content).unwrap();
    }

    let tpl_dir = tmp.join("plugin-templates");
    std::fs::create_dir_all(&tpl_dir).unwrap();
    let mut templates = HashMap::new();
    for name in [
        "adr",
        "plan",
        "codebase-research",
        "validation",
        "pr-description",
    ] {
        let pd = tpl_dir.join(format!("{name}.md"));
        std::fs::write(&pd, format!("# {name} default\n")).unwrap();
        templates.insert(
            name.to_string(),
            TemplateTiers {
                config_override: None,
                user_override: tmp.join(format!("meta/templates/{name}.md")),
                plugin_default: pd,
                config_override_source: None,
            },
        );
    }

    let tmp_dir = tmp.join("meta/tmp/visualiser");
    std::fs::create_dir_all(&tmp_dir).unwrap();

    let mut doc_paths = HashMap::new();
    doc_paths.insert("work".into(), work);

    Config {
        plugin_root: tmp.to_path_buf(),
        plugin_version: "test".into(),
        project_root: tmp.to_path_buf(),
        tmp_path: tmp_dir,
        host: "127.0.0.1".into(),
        owner_pid: 0,
        owner_start_time: None,
        log_path: tmp.join("server.log"),
        doc_paths,
        doc_types: Some(declarations::catalogue().unwrap()),
        set_presenters: None,
        templates,
        work_item: accelerator_visualiser::config::WorkItemScheme::Configured(
            work_item,
        ),
        kanban_columns: None,
        idle_timeout: None,
        editor: None,
        editor_project: None,
    }
}

async fn json_body(res: axum::response::Response) -> serde_json::Value {
    let bytes = res.into_body().collect().await.unwrap().to_bytes();
    serde_json::from_slice(&bytes).unwrap_or(serde_json::Value::Null)
}

async fn indexed_work_item_ids(cfg: Config) -> Vec<String> {
    let state = AppState::build(cfg, Arc::new(Activity::new()))
        .await
        .unwrap();
    let res = build_router(state)
        .oneshot(
            Request::builder()
                .uri("/api/docs?type=work-items")
                .body(Body::empty())
                .unwrap(),
        )
        .await
        .unwrap();
    let body = json_body(res).await;
    let mut ids: Vec<String> = body["docs"]
        .as_array()
        .expect("docs array")
        .iter()
        .filter_map(|doc| doc["workItemId"].as_str().map(str::to_owned))
        .collect();
    ids.sort();
    ids
}

#[tokio::test]
async fn tracker_pattern_keys_and_drafts_each_have_a_work_item_id() {
    let tmp = tempfile::tempdir().unwrap();
    let cfg = config_for(
        tmp.path(),
        &[
            (
                "MY_PROJ-7-foo.md",
                "---\nid: \"MY_PROJ-7\"\nexternal_id: \"MY_PROJ-7\"\ntitle: Foo\n---\n",
            ),
            ("ABC2-15-bar.md", "---\nid: \"ABC2-15\"\nexternal_id: \"ABC2-15\"\ntitle: Bar\n---\n"),
            (
                "draft-k7mq3x-baz.md",
                "---\nid: \"draft-k7mq3x\"\ntitle: Baz\n---\n",
            ),
        ],
        scheme("{tracker}", None),
    );

    assert_eq!(
        indexed_work_item_ids(cfg).await,
        vec!["ABC2-15", "MY_PROJ-7", "draft-k7mq3x"]
    );
}

#[tokio::test]
async fn a_draft_awaiting_its_tracker_key_is_indexed_and_flagged_as_a_draft() {
    let tmp = tempfile::tempdir().unwrap();
    let cfg = config_for(
        tmp.path(),
        &[
            (
                "PP-1-kept.md",
                "---\nid: \"PP-1\"\nexternal_id: \"PP-1\"\ntitle: Kept\n---\n",
            ),
            (
                "drafts/draft-k7mq3x-idea.md",
                "---\nid: \"draft-k7mq3x\"\ntitle: Idea\n---\n",
            ),
        ],
        scheme("{tracker}", None),
    );
    let state = AppState::build(cfg, Arc::new(Activity::new()))
        .await
        .unwrap();
    let res = build_router(state)
        .oneshot(
            Request::builder()
                .uri("/api/docs?type=work-items")
                .body(Body::empty())
                .unwrap(),
        )
        .await
        .unwrap();
    let body = json_body(res).await;
    let mut flagged: Vec<(String, bool)> = body["docs"]
        .as_array()
        .expect("docs array")
        .iter()
        .map(|doc| {
            (
                doc["workItemId"].as_str().unwrap_or_default().to_owned(),
                doc["draft"].as_bool().unwrap_or_default(),
            )
        })
        .collect();
    flagged.sort();

    assert_eq!(
        flagged,
        vec![
            ("PP-1".to_owned(), false),
            ("draft-k7mq3x".to_owned(), true)
        ]
    );
}

#[tokio::test]
async fn project_pattern_work_items_have_correct_slug_and_id() {
    let tmp = tempfile::tempdir().unwrap();
    let cfg = build_project_pattern_config(tmp.path());
    let activity = Arc::new(Activity::new());
    let state = AppState::build(cfg, activity).await.unwrap();
    let app = build_router(state);

    let res = app
        .oneshot(
            Request::builder()
                .uri("/api/docs?type=work-items")
                .body(Body::empty())
                .unwrap(),
        )
        .await
        .unwrap();

    assert_eq!(res.status(), StatusCode::OK);
    let body = json_body(res).await;
    let docs = body["docs"].as_array().expect("docs array");

    // Both project-prefixed files should appear.
    let by_id: HashMap<String, &serde_json::Value> = docs
        .iter()
        .filter_map(|d| {
            let id = d["workItemId"].as_str()?;
            Some((id.to_string(), d))
        })
        .collect();

    let foo = by_id.get("PROJ-0042").expect("PROJ-0042 must be indexed");
    assert_eq!(
        foo["slug"], "foo",
        "slug for PROJ-0042-foo.md should be 'foo'"
    );

    let bar = by_id.get("PROJ-0007").expect("PROJ-0007 must be indexed");
    assert_eq!(
        bar["slug"], "bar",
        "slug for PROJ-0007-bar.md should be 'bar'"
    );
}

#[tokio::test]
async fn bare_numeric_file_without_id_has_no_resolved_work_item_id() {
    // Contract-phase behaviour: the filename is no longer an identity fallback.
    // A bare-numeric file in a project-prefixed workspace that carries no `id:`
    // is still indexed as a work-item doc (by slug) but resolves to NO
    // work-item id — previously it was admitted as PROJ-0001 via the removed
    // two-pass filename fallback. Migrating the file (adding `id:`) restores it.
    let tmp = tempfile::tempdir().unwrap();
    let cfg = build_project_pattern_config(tmp.path());
    let activity = Arc::new(Activity::new());
    let state = AppState::build(cfg, activity).await.unwrap();
    let app = build_router(state);

    let res = app
        .oneshot(
            Request::builder()
                .uri("/api/docs?type=work-items")
                .body(Body::empty())
                .unwrap(),
        )
        .await
        .unwrap();

    assert_eq!(res.status(), StatusCode::OK);
    let body = json_body(res).await;
    let docs = body["docs"].as_array().expect("docs array");

    // The filename is no longer a fallback identity source: nothing resolves to
    // the would-be PROJ-0001.
    assert!(
        docs.iter()
            .all(|d| d["workItemId"].as_str() != Some("PROJ-0001")),
        "bare-numeric file must not be filename-resolved to PROJ-0001"
    );
    // It is still indexed as a work-item doc (slug derived from the filename),
    // but with no resolved work-item id.
    let legacy = docs
        .iter()
        .find(|d| d["slug"] == "legacy")
        .expect("0001-legacy.md is still indexed as a work-item doc");
    assert!(
        legacy["workItemId"].is_null(),
        "bare-numeric file without id: must have a null work-item id, got {:?}",
        legacy["workItemId"]
    );
}

#[tokio::test]
async fn default_numeric_pattern_indexes_bare_numeric_files() {
    let tmp = tempfile::tempdir().unwrap();
    let tmp = tmp.path();
    let work = tmp.join("meta/work");
    std::fs::create_dir_all(&work).unwrap();
    std::fs::write(
        work.join("0042-ship-it.md"),
        "---\nid: \"0042\"\ntitle: Ship It\nstatus: ready\n---\n",
    )
    .unwrap();

    let tpl_dir = tmp.join("plugin-templates");
    std::fs::create_dir_all(&tpl_dir).unwrap();
    let mut templates = HashMap::new();
    for name in [
        "adr",
        "plan",
        "codebase-research",
        "validation",
        "pr-description",
    ] {
        let pd = tpl_dir.join(format!("{name}.md"));
        std::fs::write(&pd, format!("# {name} default\n")).unwrap();
        templates.insert(
            name.to_string(),
            TemplateTiers {
                config_override: None,
                user_override: tmp.join(format!("meta/templates/{name}.md")),
                plugin_default: pd,
                config_override_source: None,
            },
        );
    }
    let tmp_dir = tmp.join("meta/tmp/visualiser");
    std::fs::create_dir_all(&tmp_dir).unwrap();

    let mut doc_paths = HashMap::new();
    doc_paths.insert("work".into(), work);

    let cfg = Config {
        plugin_root: tmp.to_path_buf(),
        plugin_version: "test".into(),
        project_root: tmp.to_path_buf(),
        tmp_path: tmp_dir,
        host: "127.0.0.1".into(),
        owner_pid: 0,
        owner_start_time: None,
        log_path: tmp.join("server.log"),
        doc_paths,
        doc_types: Some(declarations::catalogue().unwrap()),
        set_presenters: None,
        templates,
        work_item: accelerator_visualiser::config::WorkItemScheme::Default,
        kanban_columns: None,
        idle_timeout: None,
        editor: None,
        editor_project: None,
    };

    let activity = Arc::new(Activity::new());
    let state = AppState::build(cfg, activity).await.unwrap();
    let app = build_router(state);

    let res = app
        .oneshot(
            Request::builder()
                .uri("/api/docs?type=work-items")
                .body(Body::empty())
                .unwrap(),
        )
        .await
        .unwrap();

    assert_eq!(res.status(), StatusCode::OK);
    let body = json_body(res).await;
    let docs = body["docs"].as_array().expect("docs array");

    let entry = docs
        .iter()
        .find(|d| d["workItemId"].as_str() == Some("0042"))
        .expect("0042-ship-it.md must be indexed with id '0042'");
    assert_eq!(entry["slug"], "ship-it");
}

#[tokio::test]
async fn an_unreadable_scheme_still_serves_work_items_without_ids() {
    let tmp = tempfile::tempdir().unwrap();
    let mut cfg = config_for(
        tmp.path(),
        &[("0001-a.md", "---\nid: \"0001\"\ntitle: A\n---\n")],
        scheme("{number:04d}", None),
    );
    cfg.work_item = accelerator_visualiser::config::WorkItemScheme::Unreadable(
        "E_WORK_ID_PATTERN_INVALID: work.id_pattern 'x': bad".into(),
    );
    let state = AppState::build(cfg, Arc::new(Activity::new()))
        .await
        .unwrap();

    let res = build_router(state)
        .oneshot(
            Request::builder()
                .uri("/api/docs?type=work-items")
                .body(Body::empty())
                .unwrap(),
        )
        .await
        .unwrap();

    assert_eq!(res.status(), 200);
    let body = json_body(res).await;
    let docs = body["docs"].as_array().expect("docs array");
    assert_eq!(docs.len(), 1, "{body}");
    assert!(docs[0]["workItemId"].is_null(), "{body}");
}
