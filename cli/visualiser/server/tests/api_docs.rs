use std::sync::Arc;

use accelerator_visualiser::activity::Activity;
use accelerator_visualiser::server::{build_router, AppState};
use axum::body::Body;
use axum::http::{header, Request, StatusCode};
use http_body_util::BodyExt;
use tower::ServiceExt;

mod common;

#[tokio::test]
async fn docs_list_returns_index_entries_for_decisions() {
    let tmp = tempfile::tempdir().unwrap();
    let cfg = common::seeded_cfg(tmp.path());
    let activity = Arc::new(Activity::new());
    let state = AppState::build(cfg, activity).await.unwrap();
    let app = build_router(state);
    let res = app
        .oneshot(
            Request::builder()
                .uri("/api/docs?type=decisions")
                .body(Body::empty())
                .unwrap(),
        )
        .await
        .unwrap();
    assert_eq!(res.status(), StatusCode::OK);
    let bytes = res.into_body().collect().await.unwrap().to_bytes();
    let v: serde_json::Value = serde_json::from_slice(&bytes).unwrap();
    let arr = v["docs"].as_array().unwrap();
    assert_eq!(arr.len(), 1);
    assert_eq!(arr[0]["type"], "decisions");
    assert!(arr[0]["etag"].as_str().unwrap().starts_with("sha256-"));
}

#[tokio::test]
async fn docs_list_rejects_templates_virtual_type() {
    let tmp = tempfile::tempdir().unwrap();
    let cfg = common::seeded_cfg(tmp.path());
    let activity = Arc::new(Activity::new());
    let state = AppState::build(cfg, activity).await.unwrap();
    let app = build_router(state);
    let res = app
        .oneshot(
            Request::builder()
                .uri("/api/docs?type=templates")
                .body(Body::empty())
                .unwrap(),
        )
        .await
        .unwrap();
    assert_eq!(res.status(), StatusCode::BAD_REQUEST);
}

#[tokio::test]
async fn docs_list_rejects_unknown_type() {
    let tmp = tempfile::tempdir().unwrap();
    let cfg = common::seeded_cfg(tmp.path());
    let activity = Arc::new(Activity::new());
    let state = AppState::build(cfg, activity).await.unwrap();
    let app = build_router(state);
    let res = app
        .oneshot(
            Request::builder()
                .uri("/api/docs?type=whatever")
                .body(Body::empty())
                .unwrap(),
        )
        .await
        .unwrap();
    assert_eq!(res.status(), StatusCode::BAD_REQUEST);
}

#[tokio::test]
async fn doc_fetch_returns_body_with_strong_etag() {
    let tmp = tempfile::tempdir().unwrap();
    let cfg = common::seeded_cfg(tmp.path());
    let activity = Arc::new(Activity::new());
    let state = AppState::build(cfg, activity).await.unwrap();
    let app = build_router(state);
    let rel = "meta/decisions/ADR-0001-foo.md";
    let res = app
        .clone()
        .oneshot(
            Request::builder()
                .uri(format!("/api/docs/{rel}"))
                .body(Body::empty())
                .unwrap(),
        )
        .await
        .unwrap();
    assert_eq!(res.status(), StatusCode::OK);
    let etag = res
        .headers()
        .get(header::ETAG)
        .unwrap()
        .to_str()
        .unwrap()
        .to_string();
    assert!(etag.contains("sha256-"));

    let res = app
        .oneshot(
            Request::builder()
                .uri(format!("/api/docs/{rel}"))
                .header(header::IF_NONE_MATCH, etag)
                .body(Body::empty())
                .unwrap(),
        )
        .await
        .unwrap();
    assert_eq!(res.status(), StatusCode::NOT_MODIFIED);
}

#[tokio::test]
async fn doc_fetch_rejects_path_escape() {
    let tmp = tempfile::tempdir().unwrap();
    let cfg = common::seeded_cfg(tmp.path());
    let activity = Arc::new(Activity::new());
    let state = AppState::build(cfg, activity).await.unwrap();
    let app = build_router(state);
    let res = app
        .oneshot(
            Request::builder()
                .uri("/api/docs/../etc/passwd")
                .body(Body::empty())
                .unwrap(),
        )
        .await
        .unwrap();
    assert_eq!(res.status(), StatusCode::FORBIDDEN);
}

#[tokio::test]
async fn doc_fetch_returns_404_for_missing_file() {
    let tmp = tempfile::tempdir().unwrap();
    let cfg = common::seeded_cfg(tmp.path());
    let activity = Arc::new(Activity::new());
    let state = AppState::build(cfg, activity).await.unwrap();
    let app = build_router(state);
    let res = app
        .oneshot(
            Request::builder()
                .uri("/api/docs/meta/decisions/ADR-9999-nonexistent.md")
                .body(Body::empty())
                .unwrap(),
        )
        .await
        .unwrap();
    assert_eq!(res.status(), StatusCode::NOT_FOUND);
}

#[tokio::test]
async fn doc_fetch_handles_percent_encoded_path() {
    let tmp = tempfile::tempdir().unwrap();
    let cfg = common::seeded_cfg(tmp.path());
    let activity = Arc::new(Activity::new());
    let state = AppState::build(cfg, activity).await.unwrap();
    let app = build_router(state);
    let res = app
        .oneshot(
            Request::builder()
                .uri("/api/docs/meta/decisions/ADR%2D0001%2Dfoo.md")
                .body(Body::empty())
                .unwrap(),
        )
        .await
        .unwrap();
    assert_eq!(res.status(), StatusCode::OK);
}

#[tokio::test]
async fn docs_list_for_work_items_carries_frontmatter_status() {
    let tmp = tempfile::tempdir().unwrap();
    let cfg = common::seeded_cfg_with_work_items(tmp.path());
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
    let bytes = res.into_body().collect().await.unwrap().to_bytes();
    let v: serde_json::Value = serde_json::from_slice(&bytes).unwrap();
    let docs = v["docs"].as_array().expect("docs array");

    let by_status: std::collections::HashMap<&str, &str> =
        std::collections::HashMap::from([
            ("todo", "0001-todo-fixture"),
            ("done", "0002-done-fixture"),
            ("blocked", "0003-other-fixture"),
        ]);
    for (status, slug_prefix) in &by_status {
        let entry = docs
            .iter()
            .find(|d| {
                d["relPath"]
                    .as_str()
                    .is_some_and(|p| p.contains(slug_prefix))
            })
            .unwrap_or_else(|| panic!("expected work item {slug_prefix}"));
        assert_eq!(
            entry["frontmatter"]["status"].as_str(),
            Some(*status),
            "status pass-through broken for {slug_prefix}: got {entry}",
        );
        assert_eq!(
            entry["frontmatterState"].as_str(),
            Some("parsed"),
            "frontmatterState should be `parsed` for {slug_prefix}: got {entry}",
        );
    }
}

#[tokio::test]
async fn docs_list_returns_empty_array_for_type_with_no_files() {
    let tmp = tempfile::tempdir().unwrap();
    let cfg = common::seeded_cfg(tmp.path());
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
    let bytes = res.into_body().collect().await.unwrap().to_bytes();
    let v: serde_json::Value = serde_json::from_slice(&bytes).unwrap();
    assert_eq!(v["docs"].as_array().unwrap().len(), 0);
}

#[tokio::test]
async fn docs_list_serialises_each_document_id() {
    let tmp = tempfile::tempdir().unwrap();
    let cfg = common::seeded_cfg(tmp.path());
    std::fs::write(
        tmp.path().join("meta/plans/2026-04-19-identified.md"),
        "---\nid: \"2026-04-19-identified\"\n---\n",
    )
    .unwrap();
    let activity = Arc::new(Activity::new());
    let state = AppState::build(cfg, activity).await.unwrap();
    let app = build_router(state);
    let res = app
        .oneshot(
            Request::builder()
                .uri("/api/docs?type=plans")
                .body(Body::empty())
                .unwrap(),
        )
        .await
        .unwrap();
    assert_eq!(res.status(), StatusCode::OK);
    let bytes = res.into_body().collect().await.unwrap().to_bytes();
    let v: serde_json::Value = serde_json::from_slice(&bytes).unwrap();
    let docs = v["docs"].as_array().unwrap();
    let document_id_at = |rel_path: &str| {
        docs.iter()
            .find(|d| d["relPath"] == rel_path)
            .unwrap_or_else(|| panic!("no entry at {rel_path}: {docs:?}"))
            .get("documentId")
            .cloned()
    };
    assert_eq!(
        document_id_at("meta/plans/2026-04-19-identified.md"),
        Some(serde_json::json!("2026-04-19-identified"))
    );
    assert_eq!(
        document_id_at("meta/plans/2026-04-18-foo.md"),
        Some(serde_json::json!("2026-04-18-foo"))
    );
}

#[tokio::test]
async fn docs_list_serialises_an_id_withheld_from_its_holders() {
    let tmp = tempfile::tempdir().unwrap();
    let cfg = common::seeded_cfg(tmp.path());
    for stem in ["2026-04-19-original", "2026-04-20-copy"] {
        std::fs::write(
            tmp.path().join(format!("meta/plans/{stem}.md")),
            "---\nid: \"2026-04-19-original-plan\"\n---\n",
        )
        .unwrap();
    }
    let activity = Arc::new(Activity::new());
    let state = AppState::build(cfg, activity).await.unwrap();
    let res = build_router(state)
        .oneshot(
            Request::builder()
                .uri("/api/docs?type=plans")
                .body(Body::empty())
                .unwrap(),
        )
        .await
        .unwrap();
    let bytes = res.into_body().collect().await.unwrap().to_bytes();
    let v: serde_json::Value = serde_json::from_slice(&bytes).unwrap();
    let holders: Vec<&str> = v["docs"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|d| d["frontmatterId"] == "2026-04-19-original-plan")
        .map(|d| d["documentId"].as_str().unwrap())
        .collect();
    assert_eq!(holders, ["2026-04-19-original", "2026-04-20-copy"]);
}
