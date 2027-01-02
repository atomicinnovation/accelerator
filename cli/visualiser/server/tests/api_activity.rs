mod common;

use std::path::Path;
use std::sync::Arc;

use accelerator_visualiser::activity::Activity;
use accelerator_visualiser::activity_feed::ActivityEvent;
use accelerator_visualiser::indexer::{ChangeSink, IndexDiff};
use accelerator_visualiser::server::{build_router, AppState};
use accelerator_visualiser::sse_hub::ActionKind;
use axum::body::Body;
use axum::http::Request;
use corpus::DocTypeKey;
use http_body_util::BodyExt;
use tower::ServiceExt;

const PLAN: &str = "meta/plans/2026-04-19-identified.md";
const COPY: &str = "meta/plans/2026-04-20-copy.md";
const IDENTIFIED: &str = "---\nid: \"identified-plan\"\n---\n";

async fn state_over(root: &Path, plans: &[(&str, &str)]) -> Arc<AppState> {
    let cfg = common::seeded_cfg(root);
    for (path, content) in plans {
        std::fs::write(root.join(path), content).unwrap();
    }
    AppState::build(cfg, Arc::new(Activity::new()))
        .await
        .unwrap()
}

fn record_edit_of(state: &AppState, path: &str) {
    state.activity_feed.push(ActivityEvent {
        action: ActionKind::Edited,
        doc_type: DocTypeKey::PLANS,
        path: path.to_owned(),
        timestamp: chrono::Utc::now(),
    });
}

async fn document_ids_in_the_feed(
    state: &Arc<AppState>,
) -> Vec<serde_json::Value> {
    let response = build_router(state.clone())
        .oneshot(
            Request::builder()
                .uri("/api/activity")
                .body(Body::empty())
                .unwrap(),
        )
        .await
        .unwrap();
    let bytes = response.into_body().collect().await.unwrap().to_bytes();
    let body: serde_json::Value = serde_json::from_slice(&bytes).unwrap();
    body["events"]
        .as_array()
        .unwrap()
        .iter()
        .map(|row| row["documentId"].clone())
        .collect()
}

#[tokio::test]
async fn a_row_carries_its_documents_id() {
    let tmp = tempfile::tempdir().unwrap();
    let state = state_over(tmp.path(), &[(PLAN, IDENTIFIED)]).await;
    record_edit_of(&state, PLAN);

    assert_eq!(document_ids_in_the_feed(&state).await, ["identified-plan"]);
}

struct Unheard;

impl ChangeSink for Unheard {
    fn changed<'a>(
        &'a self,
        _diff: &'a IndexDiff,
    ) -> std::pin::Pin<Box<dyn std::future::Future<Output = ()> + Send + 'a>>
    {
        Box::pin(async {})
    }
}

async fn rescan_unheard(state: &AppState) {
    state.indexer.rescan_with_diff(&Unheard).await.unwrap();
}

#[tokio::test]
async fn every_row_of_a_deleted_document_carries_no_id() {
    let tmp = tempfile::tempdir().unwrap();
    let state = state_over(tmp.path(), &[(PLAN, IDENTIFIED)]).await;
    record_edit_of(&state, PLAN);
    record_edit_of(&state, PLAN);

    std::fs::remove_file(tmp.path().join(PLAN)).unwrap();
    rescan_unheard(&state).await;

    assert_eq!(
        document_ids_in_the_feed(&state).await,
        [serde_json::Value::Null, serde_json::Value::Null],
    );
}

#[tokio::test]
async fn an_earlier_row_follows_an_id_that_has_since_changed() {
    let tmp = tempfile::tempdir().unwrap();
    let state = state_over(tmp.path(), &[(PLAN, IDENTIFIED)]).await;
    record_edit_of(&state, PLAN);

    std::fs::write(tmp.path().join(COPY), IDENTIFIED).unwrap();
    rescan_unheard(&state).await;

    assert_eq!(
        document_ids_in_the_feed(&state).await,
        ["2026-04-19-identified"],
    );
}
