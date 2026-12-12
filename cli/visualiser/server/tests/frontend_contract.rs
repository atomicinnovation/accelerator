//! Pins the JSON the frontend's set and doc type types describe, so a
//! change to either side shows up as a change to the shared fixture.

use std::path::{Path, PathBuf};
use std::sync::Arc;

use accelerator_visualiser::activity::Activity;
use accelerator_visualiser::server::{build_router, AppState};
use axum::body::Body;
use axum::http::{Request, StatusCode};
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

fn write_at(root: &Path, file: &str, content: &str) {
    let path = root.join(file);
    std::fs::create_dir_all(path.parent().unwrap()).unwrap();
    std::fs::write(&path, content).unwrap();
    common::set_mtime_ms(&path, 1_700_000_000_000).unwrap();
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
    let state = AppState::build(cfg, Arc::new(Activity::new()))
        .await
        .unwrap();

    let served = json!({
        "documentSet": served(&state, "/api/sets/topic-research/s").await,
        "assetSet": served(&state, "/api/sets/design-inventories/i").await,
        "types": served(&state, "/api/types").await,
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
