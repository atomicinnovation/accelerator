use crate::config::WorkItemConfig;
use crate::frontmatter::{FrontmatterState, ParsedFrontmatter};
use crate::indexer::{IndexEntry, SetContext, SetDocument};
use corpus::cluster::ClusterKeyRule;
use corpus::doc_type::{DocType, Facet, Listing};
use corpus::value::{FrontmatterValue, Mapping, Scalar};
use corpus::DocTypeKey;
use std::path::{Path, PathBuf};
use std::sync::Arc;

pub fn parsed_frontmatter(json: serde_json::Value) -> FrontmatterState {
    let FrontmatterValue::Mapping(mapping) = frontmatter_value(json) else {
        panic!("frontmatter is an object");
    };
    FrontmatterState::Parsed(ParsedFrontmatter::of(mapping))
}

fn frontmatter_value(json: serde_json::Value) -> FrontmatterValue {
    use serde_json::Value as J;
    match json {
        J::Null => FrontmatterValue::Scalar(Scalar::Null),
        J::Bool(flag) => FrontmatterValue::Scalar(Scalar::Bool(flag)),
        J::Number(number) => {
            FrontmatterValue::Scalar(number.as_i64().map_or_else(
                || Scalar::Float(number.as_f64().unwrap_or_default()),
                Scalar::Int,
            ))
        }
        J::String(text) => FrontmatterValue::Scalar(Scalar::String(text)),
        J::Array(items) => FrontmatterValue::Sequence(
            items.into_iter().map(frontmatter_value).collect(),
        ),
        J::Object(fields) => {
            let mut mapping = Mapping::new();
            for (key, value) in fields {
                mapping.push(key, frontmatter_value(value));
            }
            FrontmatterValue::Mapping(mapping)
        }
    }
}

/// Test-only `IndexEntry` factory. New required fields default here in
/// one place; callers override only what they care about.
pub fn entry_for_test(
    doc_type: DocTypeKey,
    slug: &str,
    mtime_ms: i64,
    title: &str,
) -> IndexEntry {
    IndexEntry {
        r#type: doc_type,
        path: PathBuf::from(format!("/x/{slug}.md")),
        rel_path: PathBuf::from(format!("{slug}.md")),
        slug: Some(slug.to_string()),
        document_id: slug.to_string(),
        frontmatter_id: None,
        work_item_id: None,
        work_item_key: None,
        identity_key: None,
        draft: false,
        title: title.to_string(),
        frontmatter: parsed_frontmatter(serde_json::json!({})),
        work_item_refs: Vec::new(),
        mtime_ms,
        size: 0,
        etag: "sha256-x".to_string(),
        body_preview: String::new(),
        completeness: None,
        linked_count: 0,
        cluster_key: None,
        set: None,
    }
}

/// Build a test `IndexEntry` whose slug is computed from `filename` via
/// `slug::derive` under the supplied config. Useful for tests that need
/// to exercise the slug derivation end-to-end without hand-computing.
pub fn entry_for_test_with_filename(
    doc_type: DocTypeKey,
    filename: &str,
    cfg: &WorkItemConfig,
) -> IndexEntry {
    let slug = corpus::slug::derive(doc_type, filename, cfg.convention());
    let dir = doc_type.config_path_key().unwrap_or("misc");
    let path = PathBuf::from(format!("/repo/meta/{dir}/{filename}"));
    let title = slug.as_deref().unwrap_or("untitled").to_string();
    IndexEntry {
        r#type: doc_type,
        path: path.clone(),
        rel_path: PathBuf::from(format!("meta/{dir}/{filename}")),
        slug,
        document_id: filename.trim_end_matches(".md").to_string(),
        frontmatter_id: None,
        work_item_id: None,
        work_item_key: None,
        identity_key: None,
        draft: false,
        title,
        frontmatter: parsed_frontmatter(serde_json::json!({})),
        work_item_refs: Vec::new(),
        mtime_ms: 0,
        size: 0,
        etag: "sha256-x".to_string(),
        body_preview: String::new(),
        completeness: None,
        linked_count: 0,
        cluster_key: None,
        set: None,
    }
}

pub fn assembled_catalogue() -> std::sync::Arc<corpus::DocTypeCatalogue> {
    declarations::catalogue().expect("the assembled catalogue builds")
}

pub fn set_root_for_test(
    doc_type: DocTypeKey,
    set_directory: &str,
    root: &str,
    set_id: &str,
) -> IndexEntry {
    let directory = PathBuf::from(format!("/x/{set_directory}"));
    let context = Arc::new(SetContext {
        set_id: set_id.to_string(),
        set_slug: Some(set_directory.to_string()),
        set_directory: directory.clone(),
        root_rel_path: PathBuf::from(format!("{set_directory}/{root}")),
    });
    IndexEntry {
        path: directory.join(root),
        rel_path: PathBuf::from(format!("{set_directory}/{root}")),
        document_id: set_id.to_string(),
        frontmatter_id: Some(set_id.to_string()),
        frontmatter: parsed_frontmatter(serde_json::json!({})),
        set: Some(SetDocument::root(context, root.to_string())),
        ..entry_for_test(doc_type, set_directory, 0, set_directory)
    }
}

/// A member that shares every key with its root but its path, title and
/// role, so a test can tell the role apart from any missing field.
pub fn set_member_for_test(
    root: &IndexEntry,
    set_relative_path: &str,
) -> IndexEntry {
    let context = root
        .set
        .as_ref()
        .expect("a set root")
        .placement
        .context
        .clone();
    let stem = Path::new(set_relative_path)
        .file_stem()
        .map(|stem| stem.to_string_lossy().into_owned())
        .unwrap_or_default();
    IndexEntry {
        path: context.set_directory.join(set_relative_path),
        rel_path: root
            .rel_path
            .parent()
            .unwrap_or_else(|| Path::new(""))
            .join(set_relative_path),
        title: stem,
        set: Some(SetDocument::member(context, set_relative_path.to_string())),
        ..root.clone()
    }
}

static DOSSIERS: DocType = DocType {
    wire_token: "dossiers",
    config_path_key: Some("dossiers"),
    linkage_type_name: Some("dossier"),
    label: "Dossiers",
    targets_a_document: true,
    clusters_by_slug: true,
    cluster_key_rule: ClusterKeyRule::Parent,
    facets: &[Facet::Status, Facet::ClusterSlug],
    listing: Listing::Set,
    ..DocType::FLAT_DEFAULTS
};

/// A set type only tests declare, which carries every key the index's
/// maps and facets read.
pub fn dossiers() -> DocTypeKey {
    DocTypeKey::declared(&DOSSIERS)
}

pub fn dossier(set_directory: &str) -> IndexEntry {
    set_root_for_test(dossiers(), set_directory, "cover.md", set_directory)
}

#[derive(Default)]
pub struct RecordingSink {
    diffs: std::sync::Mutex<Vec<crate::indexer::IndexDiff>>,
}

impl RecordingSink {
    pub fn diffs(&self) -> Vec<crate::indexer::IndexDiff> {
        self.diffs.lock().unwrap().clone()
    }
}

impl crate::indexer::ChangeSink for RecordingSink {
    fn changed<'a>(
        &'a self,
        diff: &'a crate::indexer::IndexDiff,
    ) -> std::pin::Pin<Box<dyn std::future::Future<Output = ()> + Send + 'a>>
    {
        self.diffs.lock().unwrap().push(diff.clone());
        Box::pin(std::future::ready(()))
    }
}
