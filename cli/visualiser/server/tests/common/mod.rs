use std::collections::HashMap;
use std::path::Path;
use std::sync::Arc;

use accelerator_visualiser::activity::Activity;
use accelerator_visualiser::config::{Config, TemplateTiers};
use accelerator_visualiser::server::{build_router, AppState};
use axum::body::Body;
use axum::http::{Request, StatusCode};
use corpus::doc_type::{built_in, DeclaredSet, DocType, Listing};
use corpus::set::page::{
    Bodies, BodyRead, Entry, Mark, PageHeader, Section, SectionContent,
    SetPageDocument, SetPresenter, SetSnapshot, Text, Tone,
};
use corpus::set::{
    MemberKind, MemberSlot, Presentation, SetDeclaration, SetShape,
};
use corpus::{DocTypeCatalogue, DocTypeKey};
use http_body_util::BodyExt;
use serde_json::Value;
use tower::ServiceExt;

// Shared helper compiled into every integration test binary; only some use
// it, so binaries that don't would otherwise flag it as dead code.
// Built with the rest of the workspace, reqwest carries the rustls backend
// without a crypto provider, and building a client panics until one is
// installed, even for plain http.
#[allow(dead_code)]
pub fn http_client() -> reqwest::ClientBuilder {
    let _ = rustls::crypto::ring::default_provider().install_default();
    reqwest::Client::builder()
}

#[allow(dead_code)]
pub fn set_mtime_ms(path: &Path, ms: i64) -> std::io::Result<()> {
    use std::fs::OpenOptions;
    use std::time::{Duration, SystemTime};
    let f = OpenOptions::new().write(true).open(path)?;
    f.set_modified(SystemTime::UNIX_EPOCH + Duration::from_millis(ms as u64))
}

#[allow(dead_code)]
pub fn catalogue_with(
    extra_types: &[&'static DocType],
    extra_sets: &[DeclaredSet],
) -> Arc<DocTypeCatalogue> {
    let set_declarations: Vec<DeclaredSet> = declarations::set_declarations()
        .iter()
        .chain(extra_sets)
        .copied()
        .collect();
    catalogue_with_only_sets(extra_types, &set_declarations)
}

#[allow(dead_code)]
pub fn catalogue_with_only_sets(
    extra_types: &[&'static DocType],
    sets: &[DeclaredSet],
) -> Arc<DocTypeCatalogue> {
    let doc_types: Vec<DocTypeKey> = built_in::doc_types()
        .iter()
        .copied()
        .chain(
            extra_types
                .iter()
                .map(|declared| DocTypeKey::declared(declared)),
        )
        .collect();
    Arc::new(DocTypeCatalogue::new(&doc_types, sets).unwrap())
}

#[allow(dead_code)]
pub fn write_files(root: &Path, files: &[(&str, &str)]) {
    for (file, content) in files {
        let path = root.join(file);
        std::fs::create_dir_all(path.parent().unwrap()).unwrap();
        std::fs::write(path, content).unwrap();
    }
}

#[allow(dead_code)]
pub async fn state_for(cfg: Config) -> Arc<AppState> {
    AppState::build(cfg, Arc::new(Activity::new()))
        .await
        .unwrap()
}

#[allow(dead_code)]
pub async fn get_json(state: &Arc<AppState>, uri: &str) -> (StatusCode, Value) {
    let res = build_router(state.clone())
        .oneshot(Request::builder().uri(uri).body(Body::empty()).unwrap())
        .await
        .unwrap();
    let status = res.status();
    let bytes = res.into_body().collect().await.unwrap().to_bytes();
    let body = serde_json::from_slice(&bytes).unwrap_or(Value::Null);
    (status, body)
}

#[allow(dead_code)]
pub async fn get_text(
    state: &Arc<AppState>,
    uri: &str,
) -> (StatusCode, String) {
    let res = build_router(state.clone())
        .oneshot(Request::builder().uri(uri).body(Body::empty()).unwrap())
        .await
        .unwrap();
    let status = res.status();
    let bytes = res.into_body().collect().await.unwrap().to_bytes();
    (status, String::from_utf8(bytes.to_vec()).unwrap())
}

#[allow(dead_code)]
pub async fn get_etag(state: &Arc<AppState>, uri: &str) -> Option<String> {
    let res = build_router(state.clone())
        .oneshot(Request::builder().uri(uri).body(Body::empty()).unwrap())
        .await
        .unwrap();
    res.headers()
        .get(axum::http::header::ETAG)
        .and_then(|etag| etag.to_str().ok())
        .map(|etag| etag.trim_matches('"').to_owned())
}

#[allow(dead_code)]
pub async fn fetch_set(state: &Arc<AppState>, uri: &str) -> Value {
    let (status, body) = get_json(state, uri).await;
    assert_eq!(status, StatusCode::OK, "{uri}: {body}");
    body
}

#[allow(dead_code)]
pub async fn rescan(state: &Arc<AppState>) {
    state
        .indexer
        .rescan_with_diff(
            &accelerator_visualiser::change_broadcast::ChangeBroadcast::of(
                state,
            ),
        )
        .await
        .unwrap();
}

/// A set type only the tests declare, presented as a set page by
/// [`DigestPresenter`].
#[allow(dead_code)]
pub static JOURNALS: DocType = DocType {
    wire_token: "journals",
    config_path_key: Some("journals"),
    label: "Journals",
    listing: Listing::Set,
    ..DocType::FLAT_DEFAULTS
};

#[allow(dead_code)]
pub static JOURNAL: SetDeclaration = SetDeclaration {
    shape: SetShape {
        root: "journal.md",
        member_slots: &[
            MemberSlot {
                pattern: "entries/*.md",
                kind: MemberKind::Document,
            },
            MemberSlot {
                pattern: "img/*.png",
                kind: MemberKind::Asset,
            },
        ],
    },
    presentation: Presentation::SetPage,
    status_ramp: None,
};

#[allow(dead_code)]
pub const JOURNALS_DIR: &str = "meta/journals";

/// A path the digest asks for that no journal holds, so the route must not
/// hand it over.
#[allow(dead_code)]
pub const NOT_A_MEMBER: &str = "entries/nowhere.md";

/// Presents a journal as its `digest` view: one entry per member document,
/// asking for every member's body and one path that is no member, and
/// marking each with what the route handed over for it.
#[allow(dead_code)]
pub struct DigestPresenter;

#[allow(dead_code)]
impl DigestPresenter {
    fn asked_for(set: &SetSnapshot) -> Vec<String> {
        set.members
            .iter()
            .map(|member| member.path.clone())
            .chain(std::iter::once(NOT_A_MEMBER.to_owned()))
            .collect()
    }
}

impl SetPresenter for DigestPresenter {
    fn declaration(&self) -> &'static SetDeclaration {
        &JOURNAL
    }

    fn name(&self) -> &'static str {
        "digest"
    }

    fn bodies_needed(&self, set: &SetSnapshot) -> Vec<String> {
        Self::asked_for(set)
    }

    fn present(&self, set: &SetSnapshot, bodies: &Bodies) -> SetPageDocument {
        let handed_over = |path: &str| match bodies.body(path) {
            Some(BodyRead::Read(_)) => "read",
            Some(BodyRead::Unreadable) => "unreadable",
            None => "not handed over",
        };
        SetPageDocument {
            header: PageHeader {
                title: set.set_id.clone(),
                marks: Vec::new(),
                meta: None,
            },
            banner: None,
            default_member: None,
            sections: vec![Section {
                title: "Bodies".to_owned(),
                count: None,
                note: None,
                empty: None,
                content: SectionContent::Entries(
                    Self::asked_for(set)
                        .iter()
                        .map(|path| Entry {
                            label: Some(Text::plain(path)),
                            marks: vec![Mark::new(
                                Tone::Neutral,
                                handed_over(path),
                            )],
                            ..Entry::note(Vec::new())
                        })
                        .collect(),
                ),
            }],
            members: Vec::new(),
        }
    }
}

/// A config serving journals under `meta/journals`, with the digest as the
/// only set presenter.
#[allow(dead_code)]
pub fn journal_cfg(tmp: &Path) -> Config {
    let mut cfg = seeded_cfg(tmp);
    cfg.doc_paths
        .insert("journals".into(), tmp.join(JOURNALS_DIR));
    cfg.doc_types = Some(catalogue_with(
        &[&JOURNALS],
        &[(DocTypeKey::declared(&JOURNALS), &JOURNAL)],
    ));
    cfg.set_presenters = Some(vec![Arc::new(DigestPresenter)]);
    cfg
}

pub fn seeded_cfg(tmp: &Path) -> Config {
    let meta = tmp.join("meta");
    let decisions = meta.join("decisions");
    let plans = meta.join("plans");
    let reviews = meta.join("reviews/plans");
    let issues = meta.join("research/issues");
    let tmp_dir = meta.join("tmp/visualiser");
    for d in [&decisions, &plans, &reviews, &issues, &tmp_dir] {
        std::fs::create_dir_all(d).unwrap();
    }
    std::fs::write(
        decisions.join("ADR-0001-foo.md"),
        "---\nadr_id: ADR-0001\ntitle: The Foo Decision\n---\n# body\n",
    )
    .unwrap();
    std::fs::write(
        plans.join("2026-04-18-foo.md"),
        "---\ntitle: The Foo Plan\n---\n# body\n",
    )
    .unwrap();
    std::fs::write(
        reviews.join("2026-04-18-foo-review-1.md"),
        "---\ntarget: \"meta/plans/2026-04-18-foo.md\"\n---\n",
    )
    .unwrap();
    // One isolated RCA so the Operate phase / `root-cause-analyses` count is a
    // deterministic 1 with an unambiguous `latest`. The title/slug avoid every
    // search-suite query token so adding it cannot perturb api_search totals.
    std::fs::write(
        issues.join("2026-06-10-example-rca.md"),
        "---\ntitle: \"Example RCA\"\ntype: issue-research\nstatus: resolved\n---\n# body\n",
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
        "work-item",
        "design-gap",
        "design-inventory",
    ] {
        let pd = tpl_dir.join(format!("{name}.md"));
        std::fs::write(&pd, format!("# {name} plugin default\n")).unwrap();
        templates.insert(
            name.to_string(),
            TemplateTiers {
                config_override: None,
                user_override: meta.join(format!("templates/{name}.md")),
                plugin_default: pd,
                config_override_source: None,
            },
        );
    }

    let mut doc_paths = HashMap::new();
    doc_paths.insert("decisions".into(), decisions);
    doc_paths.insert("work".into(), meta.join("work"));
    doc_paths.insert("plans".into(), plans);
    doc_paths
        .insert("research_codebase".into(), meta.join("research/codebase"));
    doc_paths.insert("research_issues".into(), meta.join("research/issues"));
    doc_paths.insert("review_plans".into(), reviews);
    doc_paths.insert("review_prs".into(), meta.join("reviews/prs"));
    doc_paths.insert("review_work".into(), meta.join("reviews/work"));
    doc_paths.insert("validations".into(), meta.join("validations"));
    doc_paths.insert("notes".into(), meta.join("notes"));
    doc_paths.insert("prs".into(), meta.join("prs"));
    doc_paths.insert(
        "research_design_gaps".into(),
        meta.join("research/design-gaps"),
    );
    doc_paths.insert(
        "research_design_inventories".into(),
        meta.join("research/design-inventories"),
    );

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
        work_item: accelerator_visualiser::config::WorkItemScheme::Default,
        kanban_columns: None,
        idle_timeout: None,
        editor: None,
        editor_project: None,
    }
}

// Shared helper compiled into every integration test binary; only the
// work-item suites call it, so the others would flag it as dead code.
#[allow(dead_code)]
pub fn seeded_cfg_with_work_items(tmp: &Path) -> Config {
    let mut cfg = seeded_cfg(tmp);
    let work = tmp.join("meta/work");
    std::fs::create_dir_all(&work).unwrap();
    std::fs::write(
        work.join("0001-todo-fixture.md"),
        "---\ntitle: \"Todo fixture\"\ntype: adr-creation-task\nstatus: todo\n---\n# body\n",
    )
    .unwrap();
    std::fs::write(
        work.join("0002-done-fixture.md"),
        "---\ntitle: \"Done fixture\"\ntype: adr-creation-task\nstatus: done\n---\n# body\n",
    )
    .unwrap();
    std::fs::write(
        work.join("0003-other-fixture.md"),
        "---\ntitle: \"Blocked fixture\"\ntype: adr-creation-task\nstatus: blocked\n---\n# body\n",
    )
    .unwrap();
    cfg.doc_paths.insert("work".into(), work);
    cfg
}
