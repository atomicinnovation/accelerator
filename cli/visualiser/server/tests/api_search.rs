use std::path::Path;
use std::sync::Arc;

use accelerator_visualiser::activity::Activity;
use accelerator_visualiser::server::{build_router, AppState};
use axum::body::Body;
use axum::http::{Request, StatusCode};
use http_body_util::BodyExt;
use tower::ServiceExt;

mod common;

async fn fetch_search(uri: &str, state: Arc<AppState>) -> serde_json::Value {
    let app = build_router(state);
    let res = app
        .oneshot(Request::builder().uri(uri).body(Body::empty()).unwrap())
        .await
        .unwrap();
    assert_eq!(res.status(), StatusCode::OK, "expected 200 for {uri}");
    let bytes = res.into_body().collect().await.unwrap().to_bytes();
    serde_json::from_slice(&bytes).unwrap()
}

fn write_plan_dated(
    dir: &Path,
    date: &str,
    slug_tail: &str,
    title: &str,
    body: &str,
) -> std::path::PathBuf {
    let filename = format!("{date}-{slug_tail}.md");
    let content = format!("---\ntitle: \"{title}\"\n---\n{body}\n");
    let path = dir.join(&filename);
    std::fs::write(&path, content).unwrap();
    path
}

fn write_decision(
    dir: &Path,
    adr_num: &str,
    slug_tail: &str,
    title: &str,
    body: &str,
) -> std::path::PathBuf {
    let filename = format!("ADR-{adr_num}-{slug_tail}.md");
    let content = format!("---\ntitle: \"{title}\"\n---\n{body}\n");
    let path = dir.join(&filename);
    std::fs::write(&path, content).unwrap();
    path
}

#[tokio::test]
async fn empty_q_returns_200_with_empty_results() {
    let tmp = tempfile::tempdir().unwrap();
    let cfg = common::seeded_cfg(tmp.path());
    let activity = Arc::new(Activity::new());
    let state = AppState::build(cfg, activity).await.unwrap();

    let v = fetch_search("/api/search?q=", state.clone()).await;
    assert_eq!(v["results"].as_array().unwrap().len(), 0);

    let v = fetch_search("/api/search", state).await;
    assert_eq!(v["results"].as_array().unwrap().len(), 0);
}

#[tokio::test]
async fn returns_matches_across_library_doc_types() {
    let tmp = tempfile::tempdir().unwrap();
    let cfg = common::seeded_cfg(tmp.path());
    let activity = Arc::new(Activity::new());
    let state = AppState::build(cfg, activity).await.unwrap();

    let v = fetch_search("/api/search?q=foo", state).await;
    let results = v["results"].as_array().unwrap();
    let doc_types: Vec<&str> = results
        .iter()
        .map(|r| r["docType"].as_str().unwrap())
        .collect();
    assert!(doc_types.contains(&"decisions"), "got {doc_types:?}");
    assert!(doc_types.contains(&"plans"), "got {doc_types:?}");
}

#[tokio::test]
async fn excludes_templates_by_indexer_structure() {
    let tmp = tempfile::tempdir().unwrap();
    let cfg = common::seeded_cfg(tmp.path());
    let templates_dir = tmp.path().join("meta/templates");
    std::fs::create_dir_all(&templates_dir).unwrap();
    std::fs::write(
        templates_dir.join("foo-template.md"),
        "---\ntitle: \"Foo template\"\n---\n",
    )
    .unwrap();

    let activity = Arc::new(Activity::new());
    let state = AppState::build(cfg, activity).await.unwrap();

    let snapshot = state.indexer.documents_excluding_members().await;
    assert!(
        snapshot
            .iter()
            .all(|e| e.r#type != corpus::DocTypeKey::TEMPLATES),
        "Indexer::all() must not yield Templates entries",
    );

    let v = fetch_search("/api/search?q=foo", state).await;
    let results = v["results"].as_array().unwrap();
    for r in results {
        assert_ne!(r["docType"].as_str(), Some("templates"));
    }
}

#[tokio::test]
async fn case_insensitive_matching() {
    let tmp = tempfile::tempdir().unwrap();
    let cfg = common::seeded_cfg(tmp.path());
    let activity = Arc::new(Activity::new());
    let state = AppState::build(cfg, activity).await.unwrap();

    for q in ["foo", "FOO", "Foo"] {
        let uri = format!("/api/search?q={q}");
        let v = fetch_search(&uri, state.clone()).await;
        let results = v["results"].as_array().unwrap();
        assert!(!results.is_empty(), "no results for q={q}");
    }
}

#[tokio::test]
async fn bucket_1_exact_slug_first() {
    let tmp = tempfile::tempdir().unwrap();
    let cfg = common::seeded_cfg(tmp.path());
    let plans = tmp.path().join("meta/plans");
    // Entry A: slug "alpha" matches exactly; older mtime.
    let p1 = write_plan_dated(
        &plans,
        "2026-04-01",
        "alpha",
        "Some unrelated title",
        "",
    );
    common::set_mtime_ms(&p1, 1_000).unwrap();
    // Entry B: title prefix-matches "alpha"; newer mtime.
    let p2 = write_plan_dated(
        &plans,
        "2026-04-02",
        "beta",
        "Alpha plan with longer title",
        "",
    );
    common::set_mtime_ms(&p2, 9_000_000).unwrap();

    let activity = Arc::new(Activity::new());
    let state = AppState::build(cfg, activity).await.unwrap();
    let v = fetch_search("/api/search?q=alpha", state).await;
    let results = v["results"].as_array().unwrap();
    assert!(results.len() >= 2, "results: {results:?}");
    assert_eq!(results[0]["slug"].as_str(), Some("alpha"));
}

#[tokio::test]
async fn bucket_2_prefix_before_interior() {
    let tmp = tempfile::tempdir().unwrap();
    let cfg = common::seeded_cfg(tmp.path());
    let plans = tmp.path().join("meta/plans");
    let p1 =
        write_plan_dated(&plans, "2026-04-01", "plan-a", "Banana split", "");
    common::set_mtime_ms(&p1, 1_000).unwrap();
    let p2 = write_plan_dated(
        &plans,
        "2026-04-02",
        "plan-b",
        "Has banana inside",
        "",
    );
    common::set_mtime_ms(&p2, 9_000_000).unwrap();

    let activity = Arc::new(Activity::new());
    let state = AppState::build(cfg, activity).await.unwrap();
    let v = fetch_search("/api/search?q=banana", state).await;
    let results = v["results"].as_array().unwrap();
    assert!(results.len() >= 2);
    assert_eq!(results[0]["title"].as_str(), Some("Banana split"));
    assert_eq!(results[1]["title"].as_str(), Some("Has banana inside"));
}

#[tokio::test]
async fn bucket_3_title_slug_before_bucket_4_body_preview() {
    let tmp = tempfile::tempdir().unwrap();
    let cfg = common::seeded_cfg(tmp.path());
    let plans = tmp.path().join("meta/plans");
    let p1 = write_plan_dated(
        &plans,
        "2026-04-01",
        "plan-x",
        "Has zebra inside it",
        "",
    );
    common::set_mtime_ms(&p1, 1_000).unwrap();
    let p2 = write_plan_dated(
        &plans,
        "2026-04-02",
        "plan-y",
        "Totally different",
        "Mentions zebra in the body",
    );
    common::set_mtime_ms(&p2, 9_000_000).unwrap();

    let activity = Arc::new(Activity::new());
    let state = AppState::build(cfg, activity).await.unwrap();
    let v = fetch_search("/api/search?q=zebra", state).await;
    let results = v["results"].as_array().unwrap();
    assert!(results.len() >= 2);
    assert_eq!(results[0]["title"].as_str(), Some("Has zebra inside it"));
    assert_eq!(results[1]["title"].as_str(), Some("Totally different"));
}

#[tokio::test]
async fn mtime_desc_within_bucket() {
    let tmp = tempfile::tempdir().unwrap();
    let cfg = common::seeded_cfg(tmp.path());
    let plans = tmp.path().join("meta/plans");
    let p1 =
        write_plan_dated(&plans, "2026-04-01", "old", "Carrot top old", "");
    common::set_mtime_ms(&p1, 1_000).unwrap();
    let p2 =
        write_plan_dated(&plans, "2026-04-02", "new", "Carrot top new", "");
    common::set_mtime_ms(&p2, 9_000_000).unwrap();

    let activity = Arc::new(Activity::new());
    let state = AppState::build(cfg, activity).await.unwrap();
    let v = fetch_search("/api/search?q=carrot", state).await;
    let results = v["results"].as_array().unwrap();
    assert!(results.len() >= 2);
    assert_eq!(results[0]["title"].as_str(), Some("Carrot top new"));
    assert_eq!(results[1]["title"].as_str(), Some("Carrot top old"));
}

#[tokio::test]
async fn path_asc_breaks_mtime_ties() {
    let tmp = tempfile::tempdir().unwrap();
    let cfg = common::seeded_cfg(tmp.path());
    let plans = tmp.path().join("meta/plans");
    // Same date, different tails — rel_path lexicographic tiebreak.
    let p1 =
        write_plan_dated(&plans, "2026-04-01", "zzz-plan", "Date pudding", "");
    common::set_mtime_ms(&p1, 5_000_000).unwrap();
    let p2 =
        write_plan_dated(&plans, "2026-04-01", "aaa-plan", "Date pudding", "");
    common::set_mtime_ms(&p2, 5_000_000).unwrap();

    let activity = Arc::new(Activity::new());
    let state = AppState::build(cfg, activity).await.unwrap();
    let v = fetch_search("/api/search?q=date", state).await;
    let results = v["results"].as_array().unwrap();
    assert!(results.len() >= 2);
    // aaa-plan should come before zzz-plan (lexicographic path ascending).
    assert_eq!(results[0]["slug"].as_str(), Some("aaa-plan"));
    assert_eq!(results[1]["slug"].as_str(), Some("zzz-plan"));
}

#[tokio::test]
async fn slugless_entries_filtered() {
    // Verify every returned result has a non-null slug. With current
    // indexer behaviour, every enumerated entry has a derived slug,
    // but the typed `project` constructor guards against regressions.
    let tmp = tempfile::tempdir().unwrap();
    let cfg = common::seeded_cfg(tmp.path());
    let activity = Arc::new(Activity::new());
    let state = AppState::build(cfg, activity).await.unwrap();
    let v = fetch_search("/api/search?q=foo", state).await;
    let results = v["results"].as_array().unwrap();
    for r in results {
        let slug = r["slug"].as_str();
        assert!(slug.is_some(), "every result must have a non-null slug");
        assert!(!slug.unwrap().is_empty());
    }
}

#[tokio::test]
async fn does_not_search_path_or_relpath() {
    let tmp = tempfile::tempdir().unwrap();
    let cfg = common::seeded_cfg(tmp.path());
    // Query "qzx" — chosen so it doesn't appear in any seeded fixture's
    // title, slug, or body, but the tmp path always contains "meta" (not "qzx").
    let activity = Arc::new(Activity::new());
    let state = AppState::build(cfg, activity).await.unwrap();
    let v = fetch_search("/api/search?q=qzx", state).await;
    let results = v["results"].as_array().unwrap();
    assert_eq!(
        results.len(),
        0,
        "qzx must not match anything; got {results:?}"
    );
}

#[tokio::test]
async fn body_preview_substring_match() {
    let tmp = tempfile::tempdir().unwrap();
    let cfg = common::seeded_cfg(tmp.path());
    let plans = tmp.path().join("meta/plans");
    write_plan_dated(
        &plans,
        "2026-04-01",
        "narnia",
        "Unrelated",
        "body mentions kumquat fruit",
    );
    let activity = Arc::new(Activity::new());
    let state = AppState::build(cfg, activity).await.unwrap();
    let v = fetch_search("/api/search?q=kumquat", state).await;
    let results = v["results"].as_array().unwrap();
    assert!(
        results.iter().any(|r| r["slug"].as_str() == Some("narnia")),
        "expected kumquat body match, got {results:?}"
    );
}

#[tokio::test]
async fn whitespace_only_q_returns_200_with_empty_results() {
    let tmp = tempfile::tempdir().unwrap();
    let cfg = common::seeded_cfg(tmp.path());
    let activity = Arc::new(Activity::new());
    let state = AppState::build(cfg, activity).await.unwrap();
    let v = fetch_search("/api/search?q=%20%20%20", state).await;
    assert_eq!(v["results"].as_array().unwrap().len(), 0);
}

#[tokio::test]
async fn over_length_q_returns_200_with_empty_results() {
    let tmp = tempfile::tempdir().unwrap();
    let cfg = common::seeded_cfg(tmp.path());
    let plans = tmp.path().join("meta/plans");
    write_plan_dated(&plans, "2026-04-01", "match", "AAAAAAA matchable", "");
    let activity = Arc::new(Activity::new());
    let state = AppState::build(cfg, activity).await.unwrap();
    let oversized: String = "a".repeat(129);
    let uri = format!("/api/search?q={oversized}");
    let v = fetch_search(&uri, state).await;
    assert_eq!(v["results"].as_array().unwrap().len(), 0);
}

#[tokio::test]
async fn wire_field_is_mtime_ms_camelcase() {
    let tmp = tempfile::tempdir().unwrap();
    let cfg = common::seeded_cfg(tmp.path());
    let plans = tmp.path().join("meta/plans");
    write_plan_dated(&plans, "2026-04-01", "fluffy", "Fluffy something", "");
    let activity = Arc::new(Activity::new());
    let state = AppState::build(cfg, activity).await.unwrap();
    let v = fetch_search("/api/search?q=fluffy", state).await;
    let results = v["results"].as_array().unwrap();
    assert!(!results.is_empty());
    let r = &results[0];
    assert!(r.get("mtimeMs").is_some(), "expected camelCase mtimeMs");
    assert!(r.get("mtime_ms").is_none(), "snake_case must not leak");
    assert!(r.get("docType").is_some());
    assert!(r.get("title").is_some());
    assert!(r.get("slug").is_some());
    // `path` must NOT be in the wire payload (Design Decision 6).
    assert!(r.get("path").is_none(), "path must not be in wire payload");
}

#[tokio::test]
async fn non_matching_entries_are_excluded() {
    let tmp = tempfile::tempdir().unwrap();
    let cfg = common::seeded_cfg(tmp.path());
    let decisions = tmp.path().join("meta/decisions");
    // Positive: title contains "xylo".
    write_decision(&decisions, "0002", "xylo-decision", "Xylo decision", "");
    // Negative: nothing matches "xylo".
    write_decision(
        &decisions,
        "0003",
        "unrelated",
        "Totally different",
        "no body match",
    );
    let activity = Arc::new(Activity::new());
    let state = AppState::build(cfg, activity).await.unwrap();
    let v = fetch_search("/api/search?q=xylo", state).await;
    let results = v["results"].as_array().unwrap();
    let slugs: Vec<&str> = results
        .iter()
        .map(|r| r["slug"].as_str().unwrap())
        .collect();
    assert!(slugs.iter().any(|s| s.contains("xylo")));
    assert!(!slugs.iter().any(|s| s.contains("unrelated")));
}

#[tokio::test]
async fn returns_rca_for_a_title_query() {
    // An RCA under research/issues is auto-included in search (non-virtual,
    // config_path_key mapped, non-null slug), labelled/routed as an RCA — the
    // server half of AC #6 (work item 0110).
    let tmp = tempfile::tempdir().unwrap();
    let cfg = common::seeded_cfg(tmp.path());
    let issues = tmp.path().join("meta/research/issues");
    std::fs::create_dir_all(&issues).unwrap();
    std::fs::write(
        issues.join("2026-06-10-kryptonite-rca.md"),
        "---\ntitle: \"Kryptonite RCA\"\ntype: issue-research\nstatus: resolved\n---\n# body\n",
    )
    .unwrap();
    let activity = Arc::new(Activity::new());
    let state = AppState::build(cfg, activity).await.unwrap();
    let v = fetch_search("/api/search?q=kryptonite", state).await;
    let results = v["results"].as_array().unwrap();
    let rca = results
        .iter()
        .find(|r| r["docType"].as_str() == Some("root-cause-analyses"))
        .expect("RCA must appear in search results");
    assert_eq!(rca["slug"].as_str(), Some("kryptonite-rca"));
    assert!(!rca["slug"].as_str().unwrap().is_empty());
}

#[tokio::test]
async fn mixed_case_query_and_field_classify_correctly() {
    let tmp = tempfile::tempdir().unwrap();
    let cfg = common::seeded_cfg(tmp.path());
    let plans = tmp.path().join("meta/plans");
    write_plan_dated(&plans, "2026-04-01", "foo-bar", "Foo Bar Title", "");
    let activity = Arc::new(Activity::new());
    let state = AppState::build(cfg, activity).await.unwrap();
    let v = fetch_search("/api/search?q=FoO", state).await;
    let results = v["results"].as_array().unwrap();
    assert!(results
        .iter()
        .any(|r| r["slug"].as_str() == Some("foo-bar")));
}

#[tokio::test]
async fn a_row_carries_the_document_id_and_rel_path() {
    let tmp = tempfile::tempdir().unwrap();
    let cfg = common::seeded_cfg(tmp.path());
    let plans = tmp.path().join("meta/plans");
    std::fs::write(
        plans.join("2026-04-01-kiwi-identified.md"),
        "---\nid: \"2026-04-01-kiwi-identified\"\ntitle: \"Kiwi\"\n---\n",
    )
    .unwrap();
    write_plan_dated(&plans, "2026-04-02", "kiwi-anonymous", "Kiwi too", "");

    let activity = Arc::new(Activity::new());
    let state = AppState::build(cfg, activity).await.unwrap();
    let v = fetch_search("/api/search?q=kiwi", state).await;
    let results = v["results"].as_array().unwrap();
    let row_with_slug = |slug: &str| {
        results
            .iter()
            .find(|r| r["slug"] == slug)
            .unwrap_or_else(|| panic!("no row for {slug}: {results:?}"))
    };

    let identified = row_with_slug("kiwi-identified");
    assert_eq!(identified["documentId"], "2026-04-01-kiwi-identified");
    assert_eq!(
        identified["relPath"],
        "meta/plans/2026-04-01-kiwi-identified.md"
    );

    let anonymous = row_with_slug("kiwi-anonymous");
    assert_eq!(anonymous["documentId"], "2026-04-02-kiwi-anonymous");
    assert_eq!(
        anonymous["relPath"],
        "meta/plans/2026-04-02-kiwi-anonymous.md"
    );
}

#[tokio::test]
async fn a_work_items_row_carries_its_work_item_id() {
    let tmp = tempfile::tempdir().unwrap();
    let cfg = common::seeded_cfg_with_work_items(tmp.path());
    std::fs::write(
        tmp.path().join("meta/work/0099-kiwi.md"),
        "---\nid: \"0099\"\ntitle: \"Kiwi\"\n---\n",
    )
    .unwrap();

    let activity = Arc::new(Activity::new());
    let state = AppState::build(cfg, activity).await.unwrap();
    let v = fetch_search("/api/search?q=kiwi", state).await;

    assert_eq!(v["results"][0]["workItemId"], "0099");
}

async fn search_an_inventory_holding(
    files: &[(&str, &str)],
    q: &str,
) -> Vec<serde_json::Value> {
    let tmp = tempfile::tempdir().unwrap();
    let cfg = common::seeded_cfg(tmp.path());
    let inventory = tmp
        .path()
        .join("meta/research/design-inventories/2026-05-26-inv");
    std::fs::create_dir_all(&inventory).unwrap();
    std::fs::write(inventory.join("inventory.md"), "---\ntitle: Inv\n---\n")
        .unwrap();
    for (file, content) in files {
        let path = inventory.join(file);
        std::fs::create_dir_all(path.parent().unwrap()).unwrap();
        std::fs::write(path, content).unwrap();
    }
    let state = AppState::build(cfg, Arc::new(Activity::new()))
        .await
        .unwrap();
    fetch_search(&format!("/api/search?q={q}"), state).await["results"]
        .as_array()
        .unwrap()
        .clone()
}

#[tokio::test]
async fn an_asset_is_not_searchable() {
    let results = search_an_inventory_holding(
        &[("screenshots/a.png", "a.png screenshot\n")],
        "a.png",
    )
    .await;

    assert!(results.is_empty(), "{results:?}");
}

#[tokio::test]
async fn no_file_the_shape_does_not_hold_is_searchable() {
    for (file, q) in [
        ("assets/y.svg", "y.svg"),
        ("notes.txt", "notes.txt"),
        ("assets/y.svg", "quokkasvg"),
        ("notes.txt", "quokkanotes"),
    ] {
        let results = search_an_inventory_holding(
            &[(file, "quokkasvg quokkanotes y.svg notes.txt\n")],
            q,
        )
        .await;

        assert!(results.is_empty(), "{file} for {q}: {results:?}");
    }
}

#[tokio::test]
async fn a_file_the_shape_does_not_hold_is_not_searchable() {
    let results = search_an_inventory_holding(
        &[("prototype-full/x.html", "zebracorn prototype\n")],
        "zebracorn",
    )
    .await;

    assert!(results.is_empty(), "{results:?}");
}

#[tokio::test]
async fn a_member_without_readable_frontmatter_is_found_in_search_titled_by_their_filename(
) {
    let tmp = tempfile::tempdir().unwrap();
    let mut cfg = common::seeded_cfg(tmp.path());
    let topic = tmp.path().join("meta/research/topics/2026-05-26-topic");
    cfg.doc_paths.insert(
        "research_topics".into(),
        tmp.path().join("meta/research/topics"),
    );
    std::fs::create_dir_all(topic.join("findings")).unwrap();
    std::fs::write(
        topic.join("manifest.md"),
        "---\nid: \"topic\"\ntitle: Topic\n---\n",
    )
    .unwrap();
    std::fs::write(
        topic.join("findings/01-cost-model.md"),
        "Only a numbat costs this much.\n",
    )
    .unwrap();
    let state = AppState::build(cfg, Arc::new(Activity::new()))
        .await
        .unwrap();

    let results =
        fetch_search("/api/search?q=numbat", state).await["results"].clone();

    let rows = results.as_array().unwrap();
    assert_eq!(rows.len(), 1, "{results}");
    assert_eq!(rows[0]["setRelativePath"], "findings/01-cost-model.md");
    assert_eq!(rows[0]["title"], "01-cost-model.md");
}

#[tokio::test]
async fn a_manifests_row_carries_its_status_and_a_findings_row_none() {
    let tmp = tempfile::tempdir().unwrap();
    let mut cfg = common::seeded_cfg(tmp.path());
    let topics = tmp.path().join("meta/research/topics");
    cfg.doc_paths
        .insert("research_topics".into(), topics.clone());
    let topic = topics.join("2026-05-26-wombat");
    std::fs::create_dir_all(topic.join("findings")).unwrap();
    std::fs::write(
        topic.join("manifest.md"),
        "---\nid: \"wombat\"\ntitle: Wombat economics\nstatus: outlined\n---\n",
    )
    .unwrap();
    std::fs::write(
        topic.join("findings/01-wombat-costs-web.md"),
        "---\nkind: finding\ntitle: Wombat costs\nstatus: complete\n---\n",
    )
    .unwrap();
    let state = AppState::build(cfg, Arc::new(Activity::new()))
        .await
        .unwrap();

    let results =
        fetch_search("/api/search?q=wombat", state).await["results"].clone();

    let status_of = |relative_path: &str| {
        results
            .as_array()
            .unwrap()
            .iter()
            .find(|row| row["setRelativePath"] == relative_path)
            .unwrap_or_else(|| panic!("no {relative_path} row in {results}"))
            ["status"]
            .clone()
    };
    assert_eq!(status_of("manifest.md"), "outlined");
    assert_eq!(
        status_of("findings/01-wombat-costs-web.md"),
        serde_json::Value::Null
    );
}
