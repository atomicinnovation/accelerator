use std::collections::{BTreeMap, BTreeSet, HashMap, HashSet};
use std::path::{Component, Path, PathBuf};
use std::sync::Arc;

use futures::stream::{self, StreamExt};
use serde::Serialize;
use tokio::sync::{RwLock, Semaphore};

use crate::clusters::Completeness;
use crate::file_driver::{
    AssetListing, FileContent, FileDriver, FileDriverError, SetListing,
};
use crate::frontmatter::{self, FrontmatterState};
use corpus::doc_type::Listing;
use corpus::set::{pair_case_only_renames, MemberPath};
use corpus::DocTypeCatalogue;
use corpus::DocTypeKey;
use corpus::LinkageAddress;

pub const FRONTMATTER_MALFORMED: &str = "malformed";

/// Active facet selection, scoped per doc type. Empty selection ⇒ no filtering.
/// Keyed by doc type, then by facet id (e.g. "status", "clusterSlug", "project").
/// Values are the selected option ids for that facet (OR within a facet, AND
/// across facets).
pub type Selection = HashMap<DocTypeKey, HashMap<String, Vec<String>>>;

/// Aggregated per-doc-type library data used by `/api/library/structure`.
#[derive(Default, Debug)]
pub struct LibraryAggregates {
    pub per_type: HashMap<DocTypeKey, PerTypeAggregate>,
}

#[derive(Default, Debug)]
pub struct PerTypeAggregate {
    /// Total entries (selection-unaware; for hub/overview).
    pub count: usize,
    /// Entries matching this type's selection (used for list-view "N documents").
    pub filtered_count: usize,
    /// Selection-unaware: hub card always shows the absolute latest.
    pub latest: Option<LatestPreview>,
    /// `facet_options`[`facet_id`] => sorted map of option-id → count.
    /// Counts are computed with post-other-facet, pre-own-facet scoping.
    pub facet_options: HashMap<String, BTreeMap<String, usize>>,
}

#[derive(Default, Debug, Clone)]
pub struct LatestPreview {
    pub title: String,
    pub slug: Option<String>,
    /// Used as deterministic tie-break key.
    pub rel_path: String,
    pub modified_at: i64,
}

impl LatestPreview {
    fn from_entry(entry: &IndexEntry, modified_at: i64) -> Self {
        Self {
            title: entry.title.clone(),
            slug: entry.slug.clone(),
            rel_path: entry.served_rel_path(),
            modified_at,
        }
    }
}

/// Facet ids declared for a given doc type.
pub fn facets_for(doc_type: DocTypeKey) -> Vec<&'static str> {
    doc_type.facets().iter().map(|facet| facet.id()).collect()
}

/// Extracts the value an entry contributes to the given facet, or `None` when
/// the entry does not contribute to that facet at all.
pub fn extract_facet_value(
    entry: &IndexEntry,
    facet_id: &str,
) -> Option<String> {
    match facet_id {
        "status" => {
            if entry.frontmatter_state != "parsed" {
                return None;
            }
            entry
                .frontmatter
                .get("status")
                .and_then(|v| v.as_str())
                .map(std::string::ToString::to_string)
        }
        "clusterSlug" => entry.slug.clone(),
        "project" => entry.work_item_key.clone(),
        _ => None,
    }
}

/// True iff every facet in `type_selection` has a non-empty selected-options
/// list that includes the entry's value for that facet. An empty selected-
/// options list for a facet acts as a no-op (matches every entry).
pub fn entry_matches_all(
    entry: &IndexEntry,
    type_selection: Option<&HashMap<String, Vec<String>>>,
) -> bool {
    let Some(sel) = type_selection else {
        return true;
    };
    for (facet_id, options) in sel {
        if options.is_empty() {
            continue;
        }
        let Some(value) = extract_facet_value(entry, facet_id) else {
            return false;
        };
        if !options.iter().any(|o| o == &value) {
            return false;
        }
    }
    true
}

/// Like `entry_matches_all` but skips the facet equal to `except_facet`.
pub fn entry_matches_all_except(
    entry: &IndexEntry,
    type_selection: Option<&HashMap<String, Vec<String>>>,
    except_facet: &str,
) -> bool {
    let Some(sel) = type_selection else {
        return true;
    };
    for (facet_id, options) in sel {
        if facet_id == except_facet {
            continue;
        }
        if options.is_empty() {
            continue;
        }
        let Some(value) = extract_facet_value(entry, facet_id) else {
            return false;
        };
        if !options.iter().any(|o| o == &value) {
            return false;
        }
    }
    true
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct IndexEntry {
    #[serde(with = "crate::doc_type_serde")]
    pub r#type: DocTypeKey,
    pub path: PathBuf,
    #[serde(serialize_with = "serialize_served_path")]
    pub rel_path: PathBuf,
    pub slug: Option<String>,
    /// What the library's URLs call this document, which no other document
    /// of its type is called: its frontmatter `id` unless another document
    /// lays claim to it, otherwise the name its path gives it.
    pub document_id: String,
    /// The document's own non-empty frontmatter `id`, whether or not
    /// another document of the same type shares it.
    pub frontmatter_id: Option<String>,
    /// The work item's `id` frontmatter, normalised under the configured
    /// scheme; `None` for other types, an `id` the scheme does not admit, or
    /// any item while the corpus cannot be trusted.
    pub work_item_id: Option<String>,
    /// The key `work_item_id` holds under the configured scheme, which the
    /// library's project facet filters on; `None` when it holds none, or
    /// while the corpus cannot be trusted.
    pub work_item_key: Option<String>,
    /// The key every spelling of this work item joins on, which the
    /// indexes and clusters use; never served as the item's ID.
    #[serde(skip)]
    pub identity_key: Option<String>,
    /// A work item whose `id` is a draft's, which no tracker has confirmed.
    pub draft: bool,
    pub title: String,
    pub frontmatter: serde_json::Value,
    pub frontmatter_state: String,
    pub work_item_refs: Vec<String>,
    pub mtime_ms: i64,
    pub size: u64,
    pub etag: String,
    pub body_preview: String,
    /// Cluster-level Completeness back-filled by `compute_clusters_with_backfill`.
    /// Serialises as JSON `null` for orphan entries (no slug) and for entries
    /// that have not yet been through a cluster pass — kanban cards read this
    /// signal to switch to orphan rendering.
    pub completeness: Option<Completeness>,
    /// Total related-artifact count, back-filled from
    /// `count_from_resolution(resolve_related(...))`. Equals the sum of the
    /// three array lengths returned by `/api/related/{path}` for the same
    /// entry, by construction. Defaults to `0` until a cluster pass
    /// populates it.
    pub linked_count: usize,
    /// Composite cluster key resolved by walking typed-linkage frontmatter
    /// (per ADR-0034) back to a canonical work-item id. `None` when no
    /// chain reaches a work item — such entries fall back to the slug
    /// bucket (lifecycle-participating types) or a per-path orphan bucket
    /// (orphan-by-design types). Serialises on the wire as `clusterKey`.
    pub cluster_key: Option<String>,
    #[serde(flatten, serialize_with = "serialize_set_wire_fields")]
    pub set: Option<SetDocument>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct SetContext {
    pub set_id: String,
    pub set_slug: Option<String>,
    pub set_directory: PathBuf,
    pub root_rel_path: PathBuf,
}

#[derive(Debug, Clone)]
pub struct SetPlacement {
    pub context: Arc<SetContext>,
    pub set_relative_path: String,
}

impl SetPlacement {
    fn member_path(&self) -> MemberPath<'_> {
        MemberPath {
            set_directory: &self.context.set_directory,
            set_relative_path: &self.set_relative_path,
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum SetDocumentRole {
    Root,
    Member,
}

#[derive(Debug, Clone)]
pub struct SetDocument {
    pub placement: SetPlacement,
    pub role: SetDocumentRole,
}

impl SetDocument {
    pub const fn root(
        context: Arc<SetContext>,
        set_relative_path: String,
    ) -> Self {
        Self::placed(context, set_relative_path, SetDocumentRole::Root)
    }

    pub const fn member(
        context: Arc<SetContext>,
        set_relative_path: String,
    ) -> Self {
        Self::placed(context, set_relative_path, SetDocumentRole::Member)
    }

    const fn placed(
        context: Arc<SetContext>,
        set_relative_path: String,
        role: SetDocumentRole,
    ) -> Self {
        Self {
            placement: SetPlacement {
                context,
                set_relative_path,
            },
            role,
        }
    }
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct SetWireFields<'a> {
    set_id: Option<&'a str>,
    set_relative_path: Option<&'a str>,
}

fn serialize_set_wire_fields<S: serde::Serializer>(
    set: &Option<SetDocument>,
    serializer: S,
) -> Result<S::Ok, S::Error> {
    let placement = set.as_ref().map(|set| &set.placement);
    SetWireFields {
        set_id: placement.map(|p| p.context.set_id.as_str()),
        set_relative_path: placement.map(|p| p.set_relative_path.as_str()),
    }
    .serialize(serializer)
}

pub struct IndexedSet {
    pub root: IndexEntry,
    pub members: Vec<IndexEntry>,
    pub assets: Vec<AssetRecord>,
}

fn members_in<'a>(
    entries: impl Iterator<Item = &'a IndexEntry>,
    set_directory: &Path,
) -> Vec<IndexEntry> {
    let mut members: Vec<IndexEntry> = entries
        .filter(|e| e.is_member())
        .filter(|e| {
            e.set_placement()
                .is_some_and(|p| p.context.set_directory == set_directory)
        })
        .cloned()
        .collect();
    members.sort_by(|a, b| {
        a.set_placement()
            .map(|p| &p.set_relative_path)
            .cmp(&b.set_placement().map(|p| &p.set_relative_path))
    });
    members
}

fn assets_in<'a>(
    assets: impl Iterator<Item = &'a AssetRecord>,
    set_directory: &Path,
) -> Vec<AssetRecord> {
    let mut assets: Vec<AssetRecord> = assets
        .filter(|asset| asset.placement.context.set_directory == set_directory)
        .cloned()
        .collect();
    assets.sort_by(|a, b| {
        a.placement
            .set_relative_path
            .cmp(&b.placement.set_relative_path)
    });
    assets
}

fn set_id_of(
    root_frontmatter: &FrontmatterState,
    set_directory: &Path,
) -> String {
    non_empty_frontmatter_id(root_frontmatter).unwrap_or_else(|| {
        set_directory
            .file_name()
            .map(|name| name.to_string_lossy().into_owned())
            .unwrap_or_default()
    })
}

/// Test rendezvous point used by the concurrency tests to inspect
/// state at the precise moment after the secondary indexes have been
/// updated but before the `entries.write()` guard is released. Two
/// `oneshot` channels — `reached` (writer → test) and `proceed`
/// (test → writer) — give a deterministic, lost-wakeup-free
/// rendezvous.
#[cfg(test)]
pub(crate) struct PostSecondaryUpdateHook {
    pub reached: tokio::sync::oneshot::Sender<()>,
    pub proceed: tokio::sync::oneshot::Receiver<()>,
}

/// Whether the work-item corpus can be trusted for its IDs, and why not
/// when it cannot.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Trust {
    Trusted,
    Untrusted(work::corpus_trust::CorpusWarning),
}

impl Trust {
    #[must_use]
    pub const fn is_trusted(&self) -> bool {
        matches!(self, Self::Trusted)
    }

    #[must_use]
    pub const fn problem(&self) -> Option<&work::corpus_trust::CorpusWarning> {
        match self {
            Self::Trusted => None,
            Self::Untrusted(problem) => Some(problem),
        }
    }
}

/// A project-relative path as the API serves it: forward-slashed on every
/// platform.
pub fn served_path(rel_path: &Path) -> String {
    rel_path.to_string_lossy().replace('\\', "/")
}

impl IndexEntry {
    pub fn served_rel_path(&self) -> String {
        served_path(&self.rel_path)
    }

    pub fn is_member(&self) -> bool {
        self.set_role() == Some(SetDocumentRole::Member)
    }

    pub fn is_set_root(&self) -> bool {
        self.set_role() == Some(SetDocumentRole::Root)
    }

    /// No slug rule applies to a member's filename, so search keys a
    /// member on its stem.
    pub fn search_key(&self) -> Option<&str> {
        if self.is_member() {
            return Path::new(&self.set_placement()?.set_relative_path)
                .file_stem()?
                .to_str();
        }
        self.slug.as_deref()
    }

    pub fn set_placement(&self) -> Option<&SetPlacement> {
        self.set.as_ref().map(|set| &set.placement)
    }

    fn has_same_content_as(&self, other: &Self) -> bool {
        self.etag == other.etag
            && self.frontmatter_state == other.frontmatter_state
    }

    /// The cluster facts are back-filled only after a change, so an entry
    /// read afresh from unchanged content takes them from its predecessor.
    fn keep_cluster_facts_of(&mut self, previous: &Self) {
        if self.has_same_content_as(previous) {
            self.completeness.clone_from(&previous.completeness);
            self.cluster_key.clone_from(&previous.cluster_key);
            self.linked_count = previous.linked_count;
        }
    }

    fn set_role(&self) -> Option<SetDocumentRole> {
        self.set.as_ref().map(|set| set.role)
    }
}

#[derive(Debug, Clone)]
pub struct AssetRecord {
    pub doc_type: DocTypeKey,
    pub path: PathBuf,
    pub rel_path: PathBuf,
    pub placement: SetPlacement,
    pub size: u64,
    pub mtime_ms: i64,
}

impl AssetRecord {
    fn listed(
        doc_type: DocTypeKey,
        context: &Arc<SetContext>,
        asset: AssetListing,
        project_root: &Path,
    ) -> Self {
        let path = context.set_directory.join(&asset.set_relative_path);
        Self {
            doc_type,
            rel_path: path
                .strip_prefix(project_root)
                .map_or_else(|_| path.clone(), Path::to_path_buf),
            path,
            placement: SetPlacement {
                context: context.clone(),
                set_relative_path: asset.set_relative_path,
            },
            size: asset.size,
            mtime_ms: asset.mtime_ms,
        }
    }
}

#[derive(Debug, Clone)]
pub struct Change<T> {
    pub before: Option<T>,
    pub after: Option<T>,
}

#[derive(Debug, Clone, Default)]
pub struct IndexDiff {
    pub documents: Vec<Change<IndexEntry>>,
    pub assets: Vec<Change<AssetRecord>>,
}

impl IndexDiff {
    pub fn is_empty(&self) -> bool {
        self.documents.is_empty() && self.assets.is_empty()
    }

    fn between(
        before: (&[IndexEntry], &[AssetRecord]),
        after: (&[IndexEntry], &[AssetRecord]),
    ) -> Self {
        Self {
            documents: changes_between(
                before.0,
                after.0,
                |entry| &entry.path,
                IndexEntry::set_placement,
                IndexEntry::has_same_content_as,
            ),
            assets: changes_between(
                before.1,
                after.1,
                |asset| &asset.path,
                |asset| Some(&asset.placement),
                |was, now| was.size == now.size && was.mtime_ms == now.mtime_ms,
            ),
        }
    }

    fn sets_losing_members(&self) -> impl Iterator<Item = &Path> {
        let removed_members = self
            .documents
            .iter()
            .filter(|change| change.after.is_none())
            .filter_map(|change| change.before.as_ref())
            .filter(|entry| entry.is_member())
            .filter_map(IndexEntry::set_placement);
        let removed_assets = self
            .assets
            .iter()
            .filter(|change| change.after.is_none())
            .filter_map(|change| change.before.as_ref())
            .map(|asset| &asset.placement);
        removed_members
            .chain(removed_assets)
            .map(|placement| placement.context.set_directory.as_path())
    }
}

/// Every record that `after` adds, changes or drops relative to `before`.
/// A removed set document or asset and an added one that differ only in case
/// are one rename, since a case-insensitive volume lists the file by its new
/// name.
fn changes_between<T: Clone>(
    before: &[T],
    after: &[T],
    path_of: impl Fn(&T) -> &PathBuf,
    set_place_of: impl Fn(&T) -> Option<&SetPlacement>,
    unchanged: impl Fn(&T, &T) -> bool,
) -> Vec<Change<T>> {
    let split = split_by_path(before, after, &path_of, unchanged);
    let pairing =
        pair_case_only_renames(split.removed, split.added, |record| {
            set_place_of(record).map(SetPlacement::member_path)
        });
    let mut changes = split.changed;
    changes.extend(pairing.renames.into_iter().map(|rename| Change {
        before: Some(rename.from),
        after: Some(rename.to),
    }));
    changes.extend(pairing.added.into_iter().map(|record| Change {
        before: None,
        after: Some(record),
    }));
    changes.extend(pairing.removed.into_iter().map(|record| Change {
        before: Some(record),
        after: None,
    }));
    changes.sort_by_cached_key(|change| {
        change
            .after
            .as_ref()
            .or(change.before.as_ref())
            .map(|record| path_of(record).clone())
    });
    changes
}

struct PathSplit<T> {
    changed: Vec<Change<T>>,
    added: Vec<T>,
    removed: Vec<T>,
}

fn split_by_path<T: Clone>(
    before: &[T],
    after: &[T],
    path_of: &impl Fn(&T) -> &PathBuf,
    unchanged: impl Fn(&T, &T) -> bool,
) -> PathSplit<T> {
    let before_by_path: HashMap<&PathBuf, &T> = before
        .iter()
        .map(|record| (path_of(record), record))
        .collect();
    let after_paths: HashSet<&PathBuf> = after.iter().map(path_of).collect();
    let mut split = PathSplit {
        changed: Vec::new(),
        added: Vec::new(),
        removed: before
            .iter()
            .filter(|record| !after_paths.contains(path_of(record)))
            .cloned()
            .collect(),
    };
    for record in after {
        match before_by_path.get(path_of(record)) {
            Some(was) if unchanged(was, record) => {}
            Some(was) => split.changed.push(Change {
                before: Some((*was).clone()),
                after: Some(record.clone()),
            }),
            None => split.added.push(record.clone()),
        }
    }
    split
}

/// Hears what each rescan changed, in the order the rescans saw it.
pub trait ChangeSink: Send + Sync {
    fn changed<'a>(
        &'a self,
        diff: &'a IndexDiff,
    ) -> std::pin::Pin<Box<dyn std::future::Future<Output = ()> + Send + 'a>>;
}

enum ReadTarget {
    Flat {
        kind: DocTypeKey,
        path: PathBuf,
    },
    Set {
        kind: DocTypeKey,
        listing: SetListing,
    },
}

type ReadResult = Result<FileContent, FileDriverError>;

enum ReadDocuments {
    Flat(ReadFlat),
    Set(ReadSet),
}

struct ReadFlat {
    kind: DocTypeKey,
    path: PathBuf,
    content: ReadResult,
}

struct ReadSet {
    kind: DocTypeKey,
    directory: PathBuf,
    root: PathBuf,
    root_content: ReadResult,
    members: Vec<ReadMember>,
    assets: Vec<AssetListing>,
}

struct ReadMember {
    set_relative_path: String,
    path: PathBuf,
    content: ReadResult,
}

impl ReadDocuments {
    fn each_document(&self) -> Vec<(DocTypeKey, &Path, &ReadResult)> {
        match self {
            Self::Flat(flat) => vec![(flat.kind, &flat.path, &flat.content)],
            Self::Set(set) => std::iter::once((
                set.kind,
                set.root.as_path(),
                &set.root_content,
            ))
            .chain(set.members.iter().map(|member| {
                (set.kind, member.path.as_path(), &member.content)
            }))
            .collect(),
        }
    }
}

/// A set document that cannot be read is left out of the index alone,
/// with its whole set when it is the root.
fn readable_set_document(
    path: &Path,
    content: ReadResult,
) -> Option<FileContent> {
    match content {
        Ok(content) => Some(content),
        Err(FileDriverError::NotFound { .. }) => None,
        Err(error) => {
            tracing::warn!(
                path = %path.display(),
                error = %error,
                "left a set document out of the index",
            );
            None
        }
    }
}

enum Placement<'a> {
    Flat,
    SetRoot(&'a Path),
    SetMember(Arc<SetContext>, &'a str),
}

pub struct LinkKeys {
    pub slug: Option<String>,
    pub document_id: String,
}

pub fn link_keys_of(entry: &IndexEntry) -> LinkKeys {
    match entry.set_placement() {
        Some(placement) if entry.is_member() => LinkKeys {
            slug: placement.context.set_slug.clone(),
            document_id: placement.context.set_id.clone(),
        },
        _ => LinkKeys {
            slug: entry.slug.clone(),
            document_id: entry.document_id.clone(),
        },
    }
}

fn listed<'a>(
    entries: impl IntoIterator<Item = &'a IndexEntry>,
) -> impl Iterator<Item = &'a IndexEntry> {
    entries.into_iter().filter(|entry| !entry.is_member())
}

fn latest_change_of(
    entry: &IndexEntry,
    latest_change_by_set: &HashMap<PathBuf, i64>,
) -> i64 {
    entry
        .set_placement()
        .and_then(|p| latest_change_by_set.get(&p.context.set_directory))
        .copied()
        .unwrap_or(entry.mtime_ms)
}

struct IndexMaps {
    work_item_by_identity_key: HashMap<String, PathBuf>,
    documents_by_address: HashMap<LinkageAddress, PathBuf>,
    reviews_by_target: HashMap<PathBuf, BTreeSet<PathBuf>>,
    work_item_refs_by_target: HashMap<String, BTreeSet<PathBuf>>,
    latest_change_by_set: HashMap<PathBuf, i64>,
}

impl IndexMaps {
    fn build(
        records: &[IndexEntry],
        assets: &[AssetRecord],
        removals: &RemovalLedger,
        reading: &crate::config::WorkItemConfig,
        project_root: &Path,
    ) -> Self {
        let mut work_item_by_identity_key: HashMap<String, PathBuf> =
            HashMap::new();
        let mut documents_by_address: HashMap<LinkageAddress, PathBuf> =
            HashMap::new();
        for entry in listed(records) {
            if let Some(id) = identity_key_of_entry(entry) {
                hold_if_lower(&mut work_item_by_identity_key, id, &entry.path);
            }
            if let Some(address) =
                linkage_address_of(entry, reading.linkage_ids())
            {
                documents_by_address.insert(address, entry.path.clone());
            }
        }
        let reviews_by_target = reviews_by_target_of(
            listed(records),
            &documents_by_address,
            &work_item_by_identity_key,
            reading,
            project_root,
        );
        Self {
            work_item_by_identity_key,
            documents_by_address,
            reviews_by_target,
            work_item_refs_by_target: work_item_refs_by_target_of(
                records, reading,
            ),
            latest_change_by_set: latest_change_by_set_of(
                records
                    .iter()
                    .filter_map(|entry| {
                        Some((
                            &entry.set_placement()?.context.set_directory,
                            entry.mtime_ms,
                        ))
                    })
                    .chain(assets.iter().map(|asset| {
                        (&asset.placement.context.set_directory, asset.mtime_ms)
                    }))
                    .chain(removals.observed()),
            ),
        }
    }
}

fn work_item_refs_by_target_of(
    records: &[IndexEntry],
    reading: &crate::config::WorkItemConfig,
) -> HashMap<String, BTreeSet<PathBuf>> {
    let mut refs: HashMap<String, BTreeSet<PathBuf>> = HashMap::new();
    for entry in records {
        for id in identity_keys_of(entry.work_item_refs.clone(), reading) {
            if entry.identity_key.as_deref() == Some(id.as_str()) {
                continue;
            }
            refs.entry(id).or_default().insert(entry.path.clone());
        }
    }
    refs
}

fn latest_change_by_set_of<'a>(
    changes: impl IntoIterator<Item = (&'a PathBuf, i64)>,
) -> HashMap<PathBuf, i64> {
    let mut latest: HashMap<PathBuf, i64> = HashMap::new();
    for (set_directory, mtime_ms) in changes {
        latest
            .entry(set_directory.clone())
            .and_modify(|newest| *newest = (*newest).max(mtime_ms))
            .or_insert(mtime_ms);
    }
    latest
}

/// A project path as the API serves it: forward-slashed on every platform.
fn served_path(path: &Path) -> String {
    path.to_string_lossy().replace('\\', "/")
}

fn serialize_served_path<S: serde::Serializer>(
    path: &Path,
    serializer: S,
) -> Result<S::Ok, S::Error> {
    serializer.serialize_str(&served_path(path))
}

/// When each set was last seen to lose a member or asset, which its latest
/// change counts since a removed file leaves no mtime behind.
#[derive(Debug, Clone, Default)]
struct RemovalLedger {
    last_removal_observed_ms: HashMap<PathBuf, i64>,
}

impl RemovalLedger {
    fn observe(
        &mut self,
        diff: &IndexDiff,
        records: &[IndexEntry],
        now_ms: i64,
    ) {
        for set_directory in diff.sets_losing_members() {
            self.last_removal_observed_ms
                .insert(set_directory.to_path_buf(), now_ms);
        }
        let standing: HashSet<&PathBuf> = records
            .iter()
            .filter(|entry| entry.is_set_root())
            .filter_map(IndexEntry::set_placement)
            .map(|placement| &placement.context.set_directory)
            .collect();
        self.last_removal_observed_ms
            .retain(|set_directory, _| standing.contains(set_directory));
    }

    fn observed(&self) -> impl Iterator<Item = (&PathBuf, i64)> {
        self.last_removal_observed_ms
            .iter()
            .map(|(set_directory, at)| (set_directory, *at))
    }
}

struct BuiltIndex {
    records: Vec<IndexEntry>,
    assets: Vec<AssetRecord>,
    reading: Arc<crate::config::WorkItemConfig>,
    trust: Trust,
}
pub struct Indexer {
    driver: Arc<dyn FileDriver>,
    doc_types: Arc<DocTypeCatalogue>,
    /// Canonicalised once at the top of `Indexer::build`. Every
    /// secondary-index key derivation routes through this prefix so
    /// primary keys (canonical via `build_entry`) and secondary keys
    /// (lexical `project_root.join(raw)`) share the same canonical
    /// prefix. The field is module-private (no `pub`) — read-only
    /// access is exposed via `project_root()`.
    project_root: PathBuf,
    /// The scheme the server was composed with.
    configured: Arc<crate::config::WorkItemConfig>,
    /// The scheme read while the corpus cannot be trusted: one reading no
    /// IDs.
    unread: Arc<crate::config::WorkItemConfig>,
    /// Whether the corpus can be trusted for its IDs, judged under
    /// `rescan_lock` from `work_item_files`.
    trust: std::sync::RwLock<Trust>,
    /// Every work-item file's text, or `None` when it is not UTF-8, which
    /// the trust check reads instead of reading the files again.
    work_item_files: std::sync::Mutex<BTreeMap<PathBuf, Option<String>>>,
    entries: Arc<RwLock<HashMap<PathBuf, IndexEntry>>>,
    work_item_by_identity_key: Arc<RwLock<HashMap<String, PathBuf>>>,
    /// Each document's path by the typed-linkage address it answers to.
    /// Resolves `target: "plan:<id>"` references. Lock-ordering invariant:
    /// acquire after `work_item_by_identity_key` and before
    /// `reviews_by_target`.
    documents_by_address: Arc<RwLock<HashMap<LinkageAddress, PathBuf>>>,
    /// Reverse declared-link index. Keys are lexically-clean absolute
    /// paths of target plans (or any future target type); values are
    /// sets of canonicalised paths of reviews referencing the target.
    /// `BTreeSet` gives deterministic iteration order and
    /// dedup-by-construction.
    reviews_by_target: Arc<RwLock<HashMap<PathBuf, BTreeSet<PathBuf>>>>,
    /// Reverse work-item cross-ref index. Keys are work-item identity keys
    /// (as produced by `identity_keys_of`); values are sets of canonicalised
    /// paths of entries that reference that work-item via `work_item_id:`,
    /// `parent:`, or `related:` frontmatter keys.
    work_item_refs_by_target: Arc<RwLock<HashMap<String, BTreeSet<PathBuf>>>>,
    /// Lock-ordering invariant: acquire after `work_item_refs_by_target`.
    latest_change_by_set: Arc<RwLock<HashMap<PathBuf, i64>>>,
    /// Lock-ordering invariant: acquire after `latest_change_by_set`.
    assets: Arc<RwLock<HashMap<PathBuf, AssetRecord>>>,
    /// Held under `rescan_lock`.
    removals: std::sync::Mutex<RemovalLedger>,
    // Serialises rescans against refresh_one() so they cannot interleave.
    rescan_lock: Arc<Semaphore>,
    #[cfg(test)]
    test_post_secondary_update:
        tokio::sync::Mutex<Option<PostSecondaryUpdateHook>>,
    #[cfg(test)]
    rescans_waiting: std::sync::atomic::AtomicUsize,
}

impl Indexer {
    pub async fn build(
        driver: Arc<dyn FileDriver>,
        doc_types: Arc<DocTypeCatalogue>,
        project_root: PathBuf,
        work_item_cfg: Arc<crate::config::WorkItemConfig>,
    ) -> Result<Self, FileDriverError> {
        // Every path the index holds is canonical, so the root is resolved
        // once, here.
        let project_root = tokio::fs::canonicalize(&project_root)
            .await
            .map_err(|source| FileDriverError::Io {
                path: project_root.clone(),
                source,
            })?;
        let me = Self::empty(driver, doc_types, project_root, work_item_cfg);
        let first = me.build_records().await?;
        me.install(first, &RemovalLedger::default()).await;
        Ok(me)
    }

    fn empty(
        driver: Arc<dyn FileDriver>,
        doc_types: Arc<DocTypeCatalogue>,
        project_root: PathBuf,
        work_item_cfg: Arc<crate::config::WorkItemConfig>,
    ) -> Self {
        Self {
            driver,
            doc_types,
            project_root,
            unread: Arc::new(crate::config::WorkItemConfig::unreadable()),
            trust: std::sync::RwLock::new(Trust::Trusted),
            configured: work_item_cfg,
            work_item_files: std::sync::Mutex::new(BTreeMap::new()),
            entries: Arc::new(RwLock::new(HashMap::new())),
            work_item_by_identity_key: Arc::new(RwLock::new(HashMap::new())),
            documents_by_address: Arc::new(RwLock::new(HashMap::new())),
            reviews_by_target: Arc::new(RwLock::new(HashMap::new())),
            work_item_refs_by_target: Arc::new(RwLock::new(HashMap::new())),
            latest_change_by_set: Arc::new(RwLock::new(HashMap::new())),
            assets: Arc::new(RwLock::new(HashMap::new())),
            removals: std::sync::Mutex::new(RemovalLedger::default()),
            rescan_lock: Arc::new(Semaphore::new(1)),
            #[cfg(test)]
            test_post_secondary_update: tokio::sync::Mutex::new(None),
            #[cfg(test)]
            rescans_waiting: std::sync::atomic::AtomicUsize::new(0),
        }
    }

    #[cfg(test)]
    pub(crate) fn rescans_waiting(&self) -> usize {
        self.rescans_waiting
            .load(std::sync::atomic::Ordering::SeqCst)
    }

    pub fn rescan_lock(&self) -> Arc<Semaphore> {
        self.rescan_lock.clone()
    }

    /// Rescans every doc root, installs the result and hands what changed
    /// to `sink`, all under one `rescan_lock` permit, so each change is
    /// handed on once and in the order the rescans saw it.
    pub async fn rescan_with_diff(
        &self,
        sink: &dyn ChangeSink,
    ) -> Result<(), FileDriverError> {
        #[cfg(test)]
        self.rescans_waiting
            .fetch_add(1, std::sync::atomic::Ordering::SeqCst);
        // acquire() errors only if the semaphore is closed, which never happens.
        #[allow(clippy::unwrap_used)]
        let _permit = self.rescan_lock.acquire().await.unwrap();
        #[cfg(test)]
        self.rescans_waiting
            .fetch_sub(1, std::sync::atomic::Ordering::SeqCst);
        let before_documents = self.documents_including_members().await;
        let before_assets: Vec<AssetRecord> =
            self.assets.read().await.values().cloned().collect();
        let built = self.build_records().await?;
        let diff = IndexDiff::between(
            (&before_documents, &before_assets),
            (&built.records, &built.assets),
        );
        let removals = {
            let mut removals = self
                .removals
                .lock()
                .unwrap_or_else(std::sync::PoisonError::into_inner);
            removals.observe(
                &diff,
                &built.records,
                chrono::Utc::now().timestamp_millis(),
            );
            removals.clone()
        };
        self.install(built, &removals).await;
        sink.changed(&diff).await;
        Ok(())
    }

    async fn build_records(&self) -> Result<BuiltIndex, FileDriverError> {
        let read = self.read_all(self.enumerate_read_targets().await?).await;
        self.remember_work_item_files(&read);
        let trust = self.judge_trust();
        let reading = self.reading_under(&trust);
        let mut records: Vec<IndexEntry> = Vec::new();
        let mut assets: Vec<AssetRecord> = Vec::new();
        for documents in read {
            match documents {
                ReadDocuments::Flat(flat) => {
                    records.extend(self.index_flat(flat, &reading)?);
                }
                ReadDocuments::Set(set) => {
                    self.index_set(set, &reading, &mut records, &mut assets);
                }
            }
        }
        settle_set_ids(&mut records, &mut assets);
        Ok(BuiltIndex {
            records,
            assets,
            reading,
            trust,
        })
    }

    /// In doc-type and listing order, so the index builds deterministically.
    async fn enumerate_read_targets(
        &self,
    ) -> Result<Vec<ReadTarget>, FileDriverError> {
        let mut targets: Vec<ReadTarget> = Vec::new();
        for &kind in self.doc_types.doc_types() {
            if kind.is_virtual() {
                continue;
            }
            let listed = if kind.is_set() {
                self.driver.list_sets(kind).await.map(|sets| {
                    sets.into_iter()
                        .map(|listing| ReadTarget::Set { kind, listing })
                        .collect()
                })
            } else {
                self.driver.list(kind).await.map(|paths| {
                    paths
                        .into_iter()
                        .map(|path| ReadTarget::Flat { kind, path })
                        .collect::<Vec<_>>()
                })
            };
            match listed {
                Ok(listed) => targets.extend(listed),
                Err(FileDriverError::TypeNotConfigured { .. }) => {}
                Err(e) => return Err(e),
            }
        }
        Ok(targets)
    }

    /// Each read blocks on several filesystem calls, so reads overlap up to
    /// a bound; the results keep the order of `targets`.
    async fn read_all(&self, targets: Vec<ReadTarget>) -> Vec<ReadDocuments> {
        const READ_CONCURRENCY: usize = 64;
        let permits = Semaphore::new(READ_CONCURRENCY);
        stream::iter(targets)
            .map(|target| self.read_target(target, &permits))
            .buffered(READ_CONCURRENCY)
            .collect()
            .await
    }

    async fn read_target(
        &self,
        target: ReadTarget,
        permits: &Semaphore,
    ) -> ReadDocuments {
        match target {
            ReadTarget::Flat { kind, path } => {
                let content = self.read_bounded(&path, permits).await;
                ReadDocuments::Flat(ReadFlat {
                    kind,
                    path,
                    content,
                })
            }
            ReadTarget::Set { kind, listing } => {
                let SetListing {
                    directory,
                    root,
                    documents,
                    assets,
                } = listing;
                let members = documents.into_iter().map(|set_relative_path| {
                    let path = directory.join(&set_relative_path);
                    async move {
                        let content = self.read_bounded(&path, permits).await;
                        ReadMember {
                            set_relative_path,
                            path,
                            content,
                        }
                    }
                });
                let (root_content, members) = futures::future::join(
                    self.read_bounded(&root, permits),
                    futures::future::join_all(members),
                )
                .await;
                ReadDocuments::Set(ReadSet {
                    kind,
                    directory,
                    root,
                    root_content,
                    members,
                    assets,
                })
            }
        }
    }

    async fn read_bounded(
        &self,
        path: &Path,
        permits: &Semaphore,
    ) -> ReadResult {
        let _permit = permits.acquire().await;
        self.driver.read(path).await
    }

    fn remember_work_item_files(&self, read: &[ReadDocuments]) {
        *self
            .work_item_files
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner) = read
            .iter()
            .flat_map(ReadDocuments::each_document)
            .filter(|(kind, _, _)| kind.cluster_anchor())
            .filter_map(|(_, path, content)| {
                content.as_ref().ok().map(|content| {
                    (
                        path.to_path_buf(),
                        String::from_utf8(content.bytes.clone()).ok(),
                    )
                })
            })
            .collect();
    }

    fn index_flat(
        &self,
        flat: ReadFlat,
        reading: &crate::config::WorkItemConfig,
    ) -> Result<Option<IndexEntry>, FileDriverError> {
        let content = match flat.content {
            Ok(content) => content,
            Err(FileDriverError::NotFound { .. }) => return Ok(None),
            Err(error) => return Err(error),
        };
        Ok(Some(build_entry(
            flat.kind,
            flat.path,
            &content,
            &self.project_root,
            reading,
            Placement::Flat,
        )))
    }

    fn index_set(
        &self,
        set: ReadSet,
        reading: &crate::config::WorkItemConfig,
        records: &mut Vec<IndexEntry>,
        assets: &mut Vec<AssetRecord>,
    ) {
        let Some(root_content) =
            readable_set_document(&set.root, set.root_content)
        else {
            return;
        };
        let root = build_entry(
            set.kind,
            set.root.clone(),
            &root_content,
            &self.project_root,
            reading,
            Placement::SetRoot(&set.directory),
        );
        let context = root
            .set_placement()
            .map(|placement| placement.context.clone());
        records.push(root);
        let Some(context) = context else { return };
        assets.extend(set.assets.into_iter().map(|asset| {
            AssetRecord::listed(set.kind, &context, asset, &self.project_root)
        }));
        records.extend(set.members.into_iter().filter_map(|member| {
            let content = readable_set_document(&member.path, member.content)?;
            Some(build_entry(
                set.kind,
                member.path,
                &content,
                &self.project_root,
                reading,
                Placement::SetMember(
                    context.clone(),
                    &member.set_relative_path,
                ),
            ))
        }));
    }

    /// Replaces the index with `records`, swapping every map under the
    /// same ordered write locks so readers never see a partial index.
    async fn install(&self, built: BuiltIndex, removals: &RemovalLedger) {
        let BuiltIndex {
            records,
            assets,
            reading,
            trust,
        } = built;
        let maps = IndexMaps::build(
            &records,
            &assets,
            removals,
            &reading,
            &self.project_root,
        );
        let mut entries: HashMap<PathBuf, IndexEntry> = records
            .into_iter()
            .map(|entry| (entry.path.clone(), entry))
            .collect();
        publish_document_ids(&mut entries);
        let mut entries_w = self.entries.write().await;
        for (path, entry) in &mut entries {
            if let Some(previous) = entries_w.get(path) {
                entry.keep_cluster_facts_of(previous);
            }
        }
        let mut work_item_w = self.work_item_by_identity_key.write().await;
        let mut addresses_w = self.documents_by_address.write().await;
        let mut reviews_w = self.reviews_by_target.write().await;
        let mut refs_w = self.work_item_refs_by_target.write().await;
        let mut latest_w = self.latest_change_by_set.write().await;
        let mut assets_w = self.assets.write().await;
        *entries_w = entries;
        *work_item_w = maps.work_item_by_identity_key;
        *addresses_w = maps.documents_by_address;
        *reviews_w = maps.reviews_by_target;
        *refs_w = maps.work_item_refs_by_target;
        *latest_w = maps.latest_change_by_set;
        *assets_w = assets
            .into_iter()
            .map(|asset| (asset.path.clone(), asset))
            .collect();
        self.hold_trust(trust);
    }

    #[cfg(test)]
    pub(crate) async fn from_records(
        project_root: PathBuf,
        records: Vec<IndexEntry>,
    ) -> Self {
        let doc_types = crate::test_support::assembled_catalogue();
        let driver = Arc::new(crate::file_driver::LocalFileDriver::new(
            &doc_types,
            &HashMap::new(),
            vec![],
            vec![],
        ));
        let me = Self::empty(
            driver,
            doc_types,
            project_root,
            Arc::new(crate::config::WorkItemConfig::default_numeric()),
        );
        let reading = me.work_item_cfg();
        me.install(
            BuiltIndex {
                records,
                assets: Vec::new(),
                reading,
                trust: Trust::Trusted,
            },
            &RemovalLedger::default(),
        )
        .await;
        me
    }

    /// Refreshes a single index entry for the given path without a full rescan.
    ///
    /// Acquires the same `rescan_lock` that a rescan uses, so the two cannot
    /// interleave. If the file no longer exists, its entry is removed and
    /// `Ok(None)` is returned.
    ///
    /// Lock-ordering invariant: the entire update happens while holding a
    /// single `entries.write()` guard. Each secondary-index helper takes its
    /// own write lock *while* the caller holds `entries.write()`, so readers
    /// never observe a partial (entries, secondary) snapshot.
    pub async fn refresh_one(
        &self,
        path: &Path,
        sink: &dyn ChangeSink,
    ) -> Result<Option<IndexEntry>, FileDriverError> {
        if self.lies_in_a_set_doc_root(path).await {
            self.rescan_with_diff(sink).await?;
            return Ok(self.get(path).await);
        }
        let refreshed = self.refresh_entry(path, sink).await?;
        let trust_flipped = {
            // acquire() errors only if the semaphore is closed, which never happens.
            #[allow(clippy::unwrap_used)]
            let _permit = self.rescan_lock.acquire().await.unwrap();
            let now = self.judge_trust();
            let flipped = self.trust().is_trusted() != now.is_trusted();
            if !flipped {
                self.hold_trust(now);
            }
            flipped
        };
        if !trust_flipped {
            return Ok(refreshed);
        }
        self.rescan_with_diff(sink).await?;
        Ok(match refreshed {
            Some(entry) => self.get(&entry.path).await,
            None => None,
        })
    }

    /// A set document's record depends on its root, so any path in a set
    /// type's doc root is refreshed with the whole index.
    async fn lies_in_a_set_doc_root(&self, path: &Path) -> bool {
        let canonical =
            crate::watcher::canonicalise_path_or_ancestor(path).await;
        self.driver.lies_in_a_set_doc_root(&canonical)
    }

    async fn refresh_entry(
        &self,
        path: &Path,
        sink: &dyn ChangeSink,
    ) -> Result<Option<IndexEntry>, FileDriverError> {
        // acquire() errors only if the semaphore is closed, which never happens.
        #[allow(clippy::unwrap_used)]
        let _permit = self.rescan_lock.acquire().await.unwrap();

        match self.driver.read(path).await {
            Ok(content) => {
                // The driver's read() canonicalized the path internally; use
                // tokio::fs::canonicalize to get the same form as the stored key.
                let canonical = tokio::fs::canonicalize(path)
                    .await
                    .unwrap_or_else(|_| path.to_path_buf());

                let Some(kind) =
                    self.driver.kind_for_canonical_path(&canonical)
                else {
                    // Path is not under any known root; remove if present and bail.
                    // Hold entries.write() and clean each secondary index for
                    // any previous entry under this path before dropping.
                    let mut entries = self.entries.write().await;
                    let removed = entries.get(&canonical).cloned();
                    if let Some(previous) = &removed {
                        self.forget(&mut entries, previous).await;
                        publish_document_ids(&mut entries);
                    }
                    drop(entries);
                    hand_on_refreshed(removed, None, sink).await;
                    return Ok(None);
                };

                if kind.cluster_anchor() {
                    self.remember_work_item(&canonical, Some(&content));
                }
                let reading = self.work_item_cfg();
                let entry = build_entry(
                    kind,
                    canonical.clone(),
                    &content,
                    &self.project_root,
                    &reading,
                    Placement::Flat,
                );

                // Single-writer-lock invariant: hold entries.write() across
                // every secondary-index update so readers see a consistent
                // (entries, secondary) snapshot.
                let mut entries = self.entries.write().await;
                let previous = entries.get(&canonical).cloned();
                let holders_before =
                    self.work_item_by_identity_key.read().await.clone();

                update_work_item_by_identity_key(
                    &self.work_item_by_identity_key,
                    &entry,
                    previous.as_ref(),
                    &entries,
                )
                .await;
                update_documents_by_address(
                    &self.documents_by_address,
                    &reading,
                    &entry,
                    previous.as_ref(),
                )
                .await;
                // Acquire a snapshot of documents_by_address AFTER its
                // helper has folded the new entry in, so the
                // reviews_by_target update sees a consistent view.
                let addresses_snapshot =
                    self.documents_by_address.read().await.clone();
                // Snapshot work_item_by_identity_key AFTER
                // update_work_item_by_identity_key has folded the new entry
                // in, mirroring addresses_snapshot, so a typed `work-item:`
                // target resolves against a consistent view.
                let work_item_snapshot =
                    self.work_item_by_identity_key.read().await.clone();
                update_reviews_by_target(
                    &self.reviews_by_target,
                    &addresses_snapshot,
                    &work_item_snapshot,
                    &reading,
                    &self.project_root,
                    &entry,
                    previous.as_ref(),
                )
                .await;
                update_work_item_refs_by_target(
                    &self.work_item_refs_by_target,
                    &reading,
                    &entry,
                    previous.as_ref(),
                )
                .await;

                entries.insert(canonical.clone(), entry);
                publish_document_ids(&mut entries);
                let entry = entries[&canonical].clone();
                self.rehome_reviews_if_holders_moved(&holders_before, &entries)
                    .await;

                #[cfg(test)]
                if let Some(hook) =
                    self.test_post_secondary_update.lock().await.take()
                {
                    let _ = hook.reached.send(());
                    let _ = hook.proceed.await;
                }
                drop(entries);
                hand_on_refreshed(previous, Some(entry.clone()), sink).await;

                Ok(Some(entry))
            }
            Err(FileDriverError::NotFound { .. }) => {
                // Acquire the write guard FIRST, then perform the lookup
                // against it. Eliminates the read-then-write TOCTOU window
                // and keeps deletion under the same single-writer-lock
                // invariant.
                let mut entries = self.entries.write().await;
                let removed = find_entry_for_deleted(&entries, path);
                if let Some(previous) = &removed {
                    self.forget(&mut entries, previous).await;
                    publish_document_ids(&mut entries);
                }

                #[cfg(test)]
                if let Some(hook) =
                    self.test_post_secondary_update.lock().await.take()
                {
                    let _ = hook.reached.send(());
                    let _ = hook.proceed.await;
                }
                drop(entries);
                hand_on_refreshed(removed, None, sink).await;

                Ok(None)
            }
            Err(e) => Err(e),
        }
    }

    /// Drops `previous` from the entries and every secondary index, then
    /// re-homes any review whose target key it held.
    async fn forget(
        &self,
        entries: &mut HashMap<PathBuf, IndexEntry>,
        previous: &IndexEntry,
    ) {
        self.remember_work_item(&previous.path, None);
        let holders_before =
            self.work_item_by_identity_key.read().await.clone();
        remove_from_work_item_by_identity_key(
            &self.work_item_by_identity_key,
            previous,
            entries,
        )
        .await;
        remove_from_documents_by_address(
            &self.documents_by_address,
            &self.work_item_cfg(),
            previous,
        )
        .await;
        // Snapshot both id indexes AFTER their removals so a typed
        // `work-item:` target resolves against a consistent view.
        let addresses_snapshot = self.documents_by_address.read().await.clone();
        let work_item_snapshot =
            self.work_item_by_identity_key.read().await.clone();
        remove_from_reviews_by_target(
            &self.reviews_by_target,
            &addresses_snapshot,
            &work_item_snapshot,
            &self.work_item_cfg(),
            &self.project_root,
            previous,
        )
        .await;
        remove_from_work_item_refs_by_target(
            &self.work_item_refs_by_target,
            &self.work_item_cfg(),
            previous,
        )
        .await;
        entries.remove(&previous.path);
        self.rehome_reviews_if_holders_moved(&holders_before, entries)
            .await;
    }

    /// Re-resolves every review once an identity key changed holder, so a
    /// review targeting the key moves with it.
    async fn rehome_reviews_if_holders_moved(
        &self,
        holders_before: &HashMap<String, PathBuf>,
        entries: &HashMap<PathBuf, IndexEntry>,
    ) {
        let holders = self.work_item_by_identity_key.read().await.clone();
        if holders == *holders_before {
            return;
        }
        let addresses = self.documents_by_address.read().await.clone();
        *self.reviews_by_target.write().await = reviews_by_target_of(
            listed(entries.values()),
            &addresses,
            &holders,
            &self.work_item_cfg(),
            &self.project_root,
        );
    }

    #[cfg(test)]
    pub(crate) async fn install_post_secondary_update_hook(
        &self,
        hook: PostSecondaryUpdateHook,
    ) {
        *self.test_post_secondary_update.lock().await = Some(hook);
    }

    pub async fn all_by_type(&self, kind: DocTypeKey) -> Vec<IndexEntry> {
        listed(self.entries.read().await.values())
            .filter(|e| e.r#type == kind)
            .cloned()
            .collect()
    }

    pub async fn counts_by_type(&self) -> HashMap<DocTypeKey, usize> {
        let mut out: HashMap<DocTypeKey, usize> = HashMap::new();
        for entry in listed(self.entries.read().await.values()) {
            *out.entry(entry.r#type).or_insert(0) += 1;
        }
        out
    }

    /// Computes counts, the latest entry, and facet-option counts per doc type.
    /// Facet counts use post-other-facet, pre-own-facet scoping: for each facet,
    /// count over the set of entries matching every OTHER facet's selection
    /// (so toggling a value in facet B updates facet A's counts but does not
    /// hide facet A's own currently-selected option).
    // PERF: Recompute per request — same complexity class as counts_by_type
    // × the number of facets per doc type. At v1 scale (low thousands of
    // entries, ≤3 facets per type), cold runs are well under 10ms. Migrate to
    // the `state.clusters` cached pattern (see server.rs:46,82) when p95
    // handler latency exceeds ~50ms or the entry count exceeds ~10k.
    pub async fn library_aggregates(
        &self,
        selection: &Selection,
    ) -> LibraryAggregates {
        let entries = self.entries.read().await;
        let latest_change_by_set = self.latest_change_by_set.read().await;
        let mut agg = LibraryAggregates::default();

        // First pass: counts and latest preview (selection-unaware).
        for entry in listed(entries.values()) {
            let per = agg.per_type.entry(entry.r#type).or_default();
            per.count += 1;

            let preview = LatestPreview::from_entry(
                entry,
                latest_change_of(entry, &latest_change_by_set),
            );
            per.latest = Some(match per.latest.take() {
                None => preview,
                Some(existing) => {
                    if preview.modified_at > existing.modified_at
                        || (preview.modified_at == existing.modified_at
                            && preview.rel_path < existing.rel_path)
                    {
                        preview
                    } else {
                        existing
                    }
                }
            });
        }

        // Second pass: facet scoping per doc type, under the same lock.
        for (doc_type, per) in &mut agg.per_type {
            let type_selection = selection.get(doc_type);
            let type_entries: Vec<&IndexEntry> = listed(entries.values())
                .filter(|e| e.r#type == *doc_type)
                .collect();

            per.filtered_count = type_entries
                .iter()
                .filter(|e| entry_matches_all(e, type_selection))
                .count();

            for facet_id in facets_for(*doc_type) {
                let mut option_counts: BTreeMap<String, usize> =
                    BTreeMap::new();
                for entry in &type_entries {
                    if !entry_matches_all_except(
                        entry,
                        type_selection,
                        facet_id,
                    ) {
                        continue;
                    }
                    if let Some(option_id) =
                        extract_facet_value(entry, facet_id)
                    {
                        *option_counts.entry(option_id).or_insert(0) += 1;
                    }
                }
                per.facet_options
                    .insert((*facet_id).to_string(), option_counts);
            }
        }

        agg
    }

    pub async fn documents_excluding_members(&self) -> Vec<IndexEntry> {
        listed(self.entries.read().await.values())
            .cloned()
            .collect()
    }

    pub async fn documents_including_members(&self) -> Vec<IndexEntry> {
        self.entries.read().await.values().cloned().collect()
    }

    /// Reads every document in place under the index's read lock, so a
    /// caller keeping only a few of them clones only those.
    pub async fn read_documents_including_members<R>(
        &self,
        read: impl FnOnce(
            std::collections::hash_map::Values<'_, PathBuf, IndexEntry>,
        ) -> R,
    ) -> R {
        read(self.entries.read().await.values())
    }

    pub async fn indexed_set(
        &self,
        kind: DocTypeKey,
        set_id: &str,
    ) -> Option<IndexedSet> {
        let entries = self.entries.read().await;
        let assets = self.assets.read().await;
        let root = entries
            .values()
            .filter(|e| e.r#type == kind && e.is_set_root())
            .filter_map(|e| Some((e.set_placement()?.context.clone(), e)))
            .filter(|(context, _)| context.set_id == set_id)
            .min_by(|(a, _), (b, _)| a.set_directory.cmp(&b.set_directory))
            .map(|(_, root)| root.clone())?;
        let directory = root.set_placement()?.context.set_directory.clone();
        Some(IndexedSet {
            members: members_in(entries.values(), &directory),
            assets: assets_in(assets.values(), &directory),
            root,
        })
    }

    pub async fn set_members(&self, set_directory: &Path) -> Vec<IndexEntry> {
        members_in(self.entries.read().await.values(), set_directory)
    }

    pub async fn set_assets(&self, set_directory: &Path) -> Vec<AssetRecord> {
        assets_in(self.assets.read().await.values(), set_directory)
    }

    /// Returns a cloned snapshot of `work_item_by_identity_key` for callers
    /// constructing a `ClusterContext`.
    pub async fn work_item_by_identity_key_snapshot(
        &self,
    ) -> HashMap<String, PathBuf> {
        self.work_item_by_identity_key.read().await.clone()
    }

    /// Returns a cloned snapshot of `documents_by_address` for callers
    /// constructing a `ClusterContext`.
    pub async fn documents_by_address_snapshot(
        &self,
    ) -> HashMap<LinkageAddress, PathBuf> {
        self.documents_by_address.read().await.clone()
    }

    /// The work-item config IDs are read through now. Cluster-key
    /// resolution reuses it to canonicalise frontmatter values.
    pub fn work_item_cfg(&self) -> Arc<crate::config::WorkItemConfig> {
        self.reading_under(&self.trust())
    }

    /// The work-item config IDs are read through under `trust`: the
    /// configured one, or none while the corpus cannot be trusted.
    pub fn reading_under(
        &self,
        trust: &Trust,
    ) -> Arc<crate::config::WorkItemConfig> {
        match trust {
            Trust::Trusted => self.configured.clone(),
            Trust::Untrusted(_) => self.unread.clone(),
        }
    }

    /// Whether the corpus can be trusted for its IDs, as last judged.
    pub fn trust(&self) -> Trust {
        self.trust
            .read()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .clone()
    }

    /// Why the corpus cannot be trusted for its IDs, naming paths relative
    /// to the project root, while it cannot.
    pub fn untrusted_corpus_problem(&self) -> Option<String> {
        self.trust().problem().map(ToString::to_string)
    }

    /// Holds `trust` as the corpus's.
    fn hold_trust(&self, trust: Trust) {
        *self
            .trust
            .write()
            .unwrap_or_else(std::sync::PoisonError::into_inner) = trust;
    }

    /// Whether the remembered work-item files can be trusted for their IDs.
    fn judge_trust(&self) -> Trust {
        let problem = self.configured.scheme().and_then(|scheme| {
            let files = self
                .work_item_files
                .lock()
                .unwrap_or_else(std::sync::PoisonError::into_inner);
            let listing = work::work_item_files::WorkItemListing {
                files: files
                    .iter()
                    .filter_map(|(path, content)| {
                        content.as_ref().map(|content| {
                            work::work_item_files::WorkItemFile {
                                path: path.clone(),
                                content: content.clone(),
                            }
                        })
                    })
                    .collect(),
                unreadable: files
                    .iter()
                    .filter(|(_, content)| content.is_none())
                    .map(|(path, _)| work::work_item_files::UnreadableFile {
                        path: path.clone(),
                        reason: work::work_item_files::ReadFailure::Undecodable,
                    })
                    .collect(),
            };
            work::corpus_trust::refuse_untrusted(scheme, &listing)
                .err()
                .map(|refusal| {
                    refusal.relative_to(&self.project_root).warning()
                })
        });
        problem.map_or(Trust::Trusted, Trust::Untrusted)
    }

    fn remember_work_item(&self, path: &Path, content: Option<&FileContent>) {
        let mut files = self
            .work_item_files
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        match content {
            Some(content) => {
                files.insert(
                    path.to_path_buf(),
                    String::from_utf8(content.bytes.clone()).ok(),
                );
            }
            None => {
                files.remove(path);
            }
        }
    }

    /// Applies a per-path `cluster_key` map onto `IndexEntry.cluster_key`
    /// under a single `entries.write()` lock. Paths absent from
    /// `backfill` have their `cluster_key` cleared to `None`, mirroring
    /// the `apply_completeness_backfill` contract so a slug-derivation
    /// regression or removal of typed-linkage frontmatter flips the
    /// entry back to slug-bucket rendering.
    pub async fn apply_cluster_key_backfill(
        &self,
        backfill: HashMap<PathBuf, Option<String>>,
    ) {
        let mut entries = self.entries.write().await;
        for (path, entry) in entries.iter_mut() {
            entry.cluster_key = backfill.get(path).cloned().unwrap_or(None);
        }
    }

    /// Applies a per-path `Completeness` map onto `IndexEntry.completeness`
    /// under a single `entries.write()` lock. Paths absent from `entries`
    /// (because the file was deleted between Pass 1 snapshot and Pass 2
    /// apply) are silently skipped. Paths in `entries` but absent from
    /// `backfill` (orphan entries) have their `completeness` cleared to
    /// `None`, so a slug-derivation regression flips an entry to orphan
    /// rendering rather than leaving a stale cluster snapshot behind.
    pub async fn apply_completeness_backfill(
        &self,
        backfill: HashMap<PathBuf, Completeness>,
    ) {
        let mut entries = self.entries.write().await;
        for (path, entry) in entries.iter_mut() {
            entry.completeness = backfill.get(path).cloned();
        }
    }

    /// Applies a per-path `linked_count` map onto `IndexEntry.linked_count`
    /// under a single `entries.write()` lock. Paths absent from `backfill`
    /// fall back to `0`, so an entry that no longer has any cross-links
    /// drops its count rather than retaining a stale value.
    pub async fn apply_linked_count_backfill(
        &self,
        backfill: HashMap<PathBuf, usize>,
    ) {
        let mut entries = self.entries.write().await;
        for (path, entry) in entries.iter_mut() {
            entry.linked_count = backfill.get(path).copied().unwrap_or(0);
        }
    }

    pub async fn get(&self, path: &Path) -> Option<IndexEntry> {
        let guard = self.entries.read().await;
        if let Some(e) = guard.get(path) {
            return Some(e.clone());
        }
        if let Ok(canon) = std::fs::canonicalize(path) {
            return guard.get(&canon).cloned();
        }
        None
    }

    pub async fn document_at(
        &self,
        address: &LinkageAddress,
    ) -> Option<IndexEntry> {
        let path = {
            self.documents_by_address
                .read()
                .await
                .get(address)
                .cloned()?
        };
        self.get(&path).await
    }

    pub async fn work_item_by_identity_key(
        &self,
        id: &str,
    ) -> Option<IndexEntry> {
        let path = {
            self.work_item_by_identity_key
                .read()
                .await
                .get(id)
                .cloned()?
        };
        self.get(&path).await
    }

    /// Returns the project root (canonicalised at construction). Used by
    /// callers that need to construct lexical absolute keys (e.g., the
    /// related-artifacts handler).
    pub fn project_root(&self) -> &Path {
        &self.project_root
    }

    /// Returns reviews whose `target:` resolves to the given absolute path.
    /// Lock-ordering: acquires `entries.read()` *before* the secondary
    /// `reviews_by_target.read()` so readers and writers share a single
    /// canonical lock-acquisition order (entries → secondary).
    pub async fn reviews_by_target(&self, target: &Path) -> Vec<IndexEntry> {
        let key = normalize_absolute(target);
        let entries = self.entries.read().await;
        let map = self.reviews_by_target.read().await;
        let Some(paths) = map.get(&key) else {
            return Vec::new();
        };
        // BTreeSet iteration is lexical-by-path; no explicit sort.
        paths
            .iter()
            .filter_map(|p| entries.get(p).cloned())
            .collect()
    }

    /// Returns entries whose `work_item_id:`, `parent:`, or `related:` frontmatter
    /// canonicalises to the given work-item ID.
    pub async fn work_item_refs_by_id(&self, id: &str) -> Vec<IndexEntry> {
        let entries = self.entries.read().await;
        let map = self.work_item_refs_by_target.read().await;
        let Some(paths) = map.get(id) else {
            return Vec::new();
        };
        paths
            .iter()
            .filter_map(|p| entries.get(p).cloned())
            .collect()
    }

    /// Returns the resolved declared-outbound entries for the given entry:
    /// - the plan-review `target:` (if this entry is a plan-review), and
    /// - the work-items referenced via `work_item_id:`, `parent:`, `related:`.
    pub async fn declared_outbound(
        &self,
        entry: &IndexEntry,
    ) -> Vec<IndexEntry> {
        let entries = self.entries.read().await;
        let by_id = self.work_item_by_identity_key.read().await;
        let addresses = self.documents_by_address.read().await;
        let mut result: Vec<IndexEntry> = Vec::new();
        let mut seen: HashSet<PathBuf> = HashSet::new();

        // Existing: plan-review `target:` field.
        if let Some(target_key) = target_path_from_entry(
            entry,
            &addresses,
            &by_id,
            &self.work_item_cfg(),
            &self.project_root,
        ) {
            if let Some(e) = entries.get(&target_key) {
                if seen.insert(e.path.clone()) {
                    result.push(e.clone());
                }
            }
        }

        // Work-item cross-refs from `work_item_id:`, `parent:`, `related:`.
        let canon_refs = identity_keys_of(
            entry.work_item_refs.clone(),
            &self.work_item_cfg(),
        );
        for id in &canon_refs {
            if let Some(path) = by_id.get(id) {
                if path != &entry.path {
                    if let Some(e) = entries.get(path) {
                        if seen.insert(e.path.clone()) {
                            result.push(e.clone());
                        }
                    }
                }
            }
        }

        result
    }
}

/// Lexically clean an absolute path: collapse `.` and `..` segments
/// without touching the filesystem.
///
/// Algorithm:
///   - walk path components left to right;
///   - skip `Component::CurDir` (`.`);
///   - on `Component::ParentDir` (`..`) pop the last `Normal` component
///     if any, else discard (do not escape root);
///   - keep `Component::RootDir` and `Component::Prefix` as-is;
///   - rejoin via `PathBuf::push`.
///
/// Does NOT perform Unicode normalisation, case folding, trailing-slash
/// stripping, or symlink resolution. Read/write parity in the
/// reverse-index keying relies on `project_root` being canonical (set
/// once at `Indexer::build`) so both sides land at the same form.
fn normalize_absolute(path: &Path) -> PathBuf {
    let mut out = PathBuf::new();
    for c in path.components() {
        match c {
            Component::Prefix(_) | Component::RootDir => {
                out.push(c.as_os_str());
            }
            Component::CurDir => {}
            Component::ParentDir => {
                // Pop only Normal components; never pop past RootDir/Prefix.
                let popped = out
                    .components()
                    .next_back()
                    .is_some_and(|c| matches!(c, Component::Normal(_)));
                if popped {
                    out.pop();
                }
            }
            Component::Normal(s) => out.push(s),
        }
    }
    out
}

/// Resolves a review/validation `target:` value to the target artifact's path.
///
/// Accepts, per ADR-0034 §"Forms":
///   - Path form: `target: "meta/plans/2026-...md"` — resolved via
///     `normalize_target_key` against `project_root`.
///   - Typed `plan:` form: `target: "plan:<plan-id>"` — resolved via
///     the `documents_by_address` index (the plan's `id:` field, or its
///     filename stem when it has none).
///   - Typed `work-item:` form: `target: "work-item:NNNN"` — resolved via
///     the `work_item_by_identity_key` index under the raw id's identity key,
///     so any spelling of the item resolves, as clustering does. Resolving
///     it here keeps the path-keyed `reviews_by_target` reverse index
///     populated.
///
/// Returns `None` for entries that carry no `target:`, or for `adr:`/`pr:`
/// targets (no corpus path).
pub(crate) fn target_path_from_entry(
    entry: &IndexEntry,
    documents_by_address: &HashMap<LinkageAddress, PathBuf>,
    work_item_by_identity_key: &HashMap<String, PathBuf>,
    work_item_cfg: &crate::config::WorkItemConfig,
    project_root: &Path,
) -> Option<PathBuf> {
    corpus::cluster::target_path_from_entry(
        entry.r#type,
        entry.frontmatter.get("target").and_then(|v| v.as_str()),
        documents_by_address,
        work_item_by_identity_key,
        work_item_cfg.convention(),
        project_root,
    )
}

/// Pure function over a held entries snapshot — direct map lookup first,
/// then fall back to canonicalised parent + filename matching to handle
/// macOS `/var` → `/private/var` indirection. The file is gone, so we
/// can no longer canonicalise the path itself; the parent directory still
/// exists and can be canonicalised.
fn find_entry_for_deleted(
    entries: &HashMap<PathBuf, IndexEntry>,
    path: &Path,
) -> Option<IndexEntry> {
    if let Some(e) = entries.get(path) {
        return Some(e.clone());
    }
    let filename = path.file_name()?;
    let canonical_parent =
        path.parent().and_then(|p| std::fs::canonicalize(p).ok())?;
    entries
        .values()
        .find(|e| {
            e.path.file_name() == Some(filename)
                && e.path.parent() == Some(canonical_parent.as_path())
        })
        .cloned()
}

// The secondary-index helpers below are async only for the per-index
// `RwLock::write().await`, and must be called while the caller holds
// `entries.write()`, per the lock-ordering invariant on `Indexer`.

/// Gives `key` to `path` when nothing holds it or `path` sorts lower than
/// its holder, so two files sharing an identity key resolve to the same
/// one whatever order they are read in.
fn hold_if_lower(map: &mut HashMap<String, PathBuf>, key: String, path: &Path) {
    map.entry(key)
        .and_modify(|holder| {
            if path < holder.as_path() {
                *holder = path.to_path_buf();
            }
        })
        .or_insert_with(|| path.to_path_buf());
}

/// Takes `key` from `leaving` when it holds it, handing it to the lowest
/// other path in `entries` sharing it.
fn release(
    map: &mut HashMap<String, PathBuf>,
    key: &str,
    leaving: &Path,
    entries: &HashMap<PathBuf, IndexEntry>,
) {
    if map.get(key).map(PathBuf::as_path) != Some(leaving) {
        return;
    }
    let next = listed(entries.values())
        .filter(|entry| entry.path != leaving)
        .filter(|entry| identity_key_of_entry(entry).as_deref() == Some(key))
        .map(|entry| entry.path.clone())
        .min();
    match next {
        Some(path) => {
            map.insert(key.to_owned(), path);
        }
        None => {
            map.remove(key);
        }
    }
}

async fn update_work_item_by_identity_key(
    map: &Arc<RwLock<HashMap<String, PathBuf>>>,
    new_entry: &IndexEntry,
    previous: Option<&IndexEntry>,
    entries: &HashMap<PathBuf, IndexEntry>,
) {
    let prev_id = previous.and_then(identity_key_of_entry);
    let next_id = identity_key_of_entry(new_entry);
    let mut m = map.write().await;
    if let Some(ref prev_id) = prev_id {
        if Some(prev_id.as_str()) != next_id.as_deref() {
            release(&mut m, prev_id, &new_entry.path, entries);
        }
    }
    if let Some(id) = next_id {
        hold_if_lower(&mut m, id, &new_entry.path);
    }
}

async fn update_documents_by_address(
    map: &Arc<RwLock<HashMap<LinkageAddress, PathBuf>>>,
    work_item_cfg: &crate::config::WorkItemConfig,
    new_entry: &IndexEntry,
    previous: Option<&IndexEntry>,
) {
    let ids = work_item_cfg.linkage_ids();
    let previous_address =
        previous.and_then(|previous| linkage_address_of(previous, ids));
    let next_address = linkage_address_of(new_entry, ids);
    let mut m = map.write().await;
    if let Some(previous_address) = previous_address {
        if Some(&previous_address) != next_address.as_ref() {
            m.remove(&previous_address);
        }
    }
    if let Some(address) = next_address {
        m.insert(address, new_entry.path.clone());
    }
}

async fn update_reviews_by_target(
    map: &Arc<RwLock<HashMap<PathBuf, BTreeSet<PathBuf>>>>,
    documents_by_address: &HashMap<LinkageAddress, PathBuf>,
    work_item_by_identity_key: &HashMap<String, PathBuf>,
    work_item_cfg: &crate::config::WorkItemConfig,
    project_root: &Path,
    new_entry: &IndexEntry,
    previous: Option<&IndexEntry>,
) {
    // The remove-then-insert is unconditional even when prev_target ==
    // next_target. An earlier short-circuit on equal targets masked a
    // path-change leak: if the *review's own* file is renamed (path
    // changes) while its `target:` is unchanged, the old path would
    // remain in the BTreeSet under the still-current target key. Always
    // removing `previous.path` and inserting `new_entry.path` keeps the
    // contract correct on rename. BTreeSet ops are O(log n) so the
    // redundant work is negligible at v1 scale.
    let prev_target = previous.and_then(|p| {
        target_path_from_entry(
            p,
            documents_by_address,
            work_item_by_identity_key,
            work_item_cfg,
            project_root,
        )
    });
    let next_target = target_path_from_entry(
        new_entry,
        documents_by_address,
        work_item_by_identity_key,
        work_item_cfg,
        project_root,
    );
    let mut m = map.write().await;
    if let (Some(t), Some(prev)) = (&prev_target, previous) {
        if let Some(set) = m.get_mut(t) {
            set.remove(&prev.path);
            if set.is_empty() {
                m.remove(t);
            }
        }
    }
    if let Some(t) = next_target {
        m.entry(t).or_default().insert(new_entry.path.clone());
    }
}

async fn remove_from_work_item_by_identity_key(
    map: &Arc<RwLock<HashMap<String, PathBuf>>>,
    previous: &IndexEntry,
    entries: &HashMap<PathBuf, IndexEntry>,
) {
    if let Some(id) = identity_key_of_entry(previous) {
        release(&mut *map.write().await, &id, &previous.path, entries);
    }
}

async fn remove_from_documents_by_address(
    map: &Arc<RwLock<HashMap<LinkageAddress, PathBuf>>>,
    work_item_cfg: &crate::config::WorkItemConfig,
    previous: &IndexEntry,
) {
    let address = linkage_address_of(previous, work_item_cfg.linkage_ids());
    if let Some(address) = address {
        map.write().await.remove(&address);
    }
}

/// Every review, by the path of the document it targets.
fn reviews_by_target_of<'a>(
    entries: impl IntoIterator<Item = &'a IndexEntry>,
    documents_by_address: &HashMap<LinkageAddress, PathBuf>,
    work_item_by_identity_key: &HashMap<String, PathBuf>,
    work_item_cfg: &crate::config::WorkItemConfig,
    project_root: &Path,
) -> HashMap<PathBuf, BTreeSet<PathBuf>> {
    let mut reviews: HashMap<PathBuf, BTreeSet<PathBuf>> = HashMap::new();
    for entry in entries {
        if let Some(target) = target_path_from_entry(
            entry,
            documents_by_address,
            work_item_by_identity_key,
            work_item_cfg,
            project_root,
        ) {
            reviews
                .entry(target)
                .or_default()
                .insert(entry.path.clone());
        }
    }
    reviews
}

async fn remove_from_reviews_by_target(
    map: &Arc<RwLock<HashMap<PathBuf, BTreeSet<PathBuf>>>>,
    documents_by_address: &HashMap<LinkageAddress, PathBuf>,
    work_item_by_identity_key: &HashMap<String, PathBuf>,
    work_item_cfg: &crate::config::WorkItemConfig,
    project_root: &Path,
    previous: &IndexEntry,
) {
    if let Some(target_key) = target_path_from_entry(
        previous,
        documents_by_address,
        work_item_by_identity_key,
        work_item_cfg,
        project_root,
    ) {
        let mut m = map.write().await;
        if let Some(set) = m.get_mut(&target_key) {
            set.remove(&previous.path);
            if set.is_empty() {
                m.remove(&target_key);
            }
        }
    }
}

/// A work item's frontmatter `id` as shown and as joined, warning when a
/// non-blank one reads as neither.
fn work_item_identity(
    raw: &str,
    work_item_cfg: &crate::config::WorkItemConfig,
    path: &Path,
) -> (Option<String>, Option<String>) {
    let trimmed = raw.trim();
    let shown = work_item_cfg.displayed_id(trimmed);
    let identity = work_item_cfg.identity_key(trimmed);
    if !trimmed.is_empty() && shown.is_none() && identity.is_none() {
        tracing::warn!(
            file = %path.display(),
            key = "id",
            value = raw,
            "work-item identity frontmatter value failed shape validation",
        );
    }
    (shown, identity)
}

/// The identity key a raw cross-reference, bare or a typed `work-item:`
/// reference, joins `work_item_by_identity_key` on, or `None` for a value
/// that names no work item.
pub fn identity_key_of(
    raw: &str,
    cfg: &crate::config::WorkItemConfig,
) -> Option<String> {
    match corpus::parse_typed_ref(raw) {
        Some(corpus::TypedRef::WorkItem(id)) => cfg.identity_key(&id),
        Some(_) => None,
        None => cfg.identity_key(raw),
    }
}

/// The identity keys of raw cross-references, malformed values dropped and
/// duplicates removed, in first-seen order.
pub fn identity_keys_of(
    raw: Vec<String>,
    cfg: &crate::config::WorkItemConfig,
) -> Vec<String> {
    let mut seen: HashSet<String> = HashSet::new();
    let mut result: Vec<String> = Vec::new();
    for r in raw {
        let Some(canonical) = identity_key_of(&r, cfg) else {
            continue;
        };
        if seen.insert(canonical.clone()) {
            result.push(canonical);
        }
    }
    result
}

async fn update_work_item_refs_by_target(
    map: &Arc<RwLock<HashMap<String, BTreeSet<PathBuf>>>>,
    cfg: &crate::config::WorkItemConfig,
    new_entry: &IndexEntry,
    previous: Option<&IndexEntry>,
) {
    let prev_refs = previous
        .map(|p| identity_keys_of(p.work_item_refs.clone(), cfg))
        .unwrap_or_default();
    let next_refs = identity_keys_of(new_entry.work_item_refs.clone(), cfg);
    let mut m = map.write().await;
    // Remove the previous entry's path from all its canonical IDs.
    if let Some(prev) = previous {
        for id in &prev_refs {
            if let Some(set) = m.get_mut(id) {
                set.remove(&prev.path);
                if set.is_empty() {
                    m.remove(id);
                }
            }
        }
    }
    // Insert the new entry's path under all its canonical IDs (excluding self-refs).
    for id in &next_refs {
        if new_entry.identity_key.as_deref() == Some(id.as_str()) {
            continue;
        }
        m.entry(id.clone())
            .or_default()
            .insert(new_entry.path.clone());
    }
}

async fn remove_from_work_item_refs_by_target(
    map: &Arc<RwLock<HashMap<String, BTreeSet<PathBuf>>>>,
    cfg: &crate::config::WorkItemConfig,
    previous: &IndexEntry,
) {
    let refs = identity_keys_of(previous.work_item_refs.clone(), cfg);
    if refs.is_empty() {
        return;
    }
    let mut m = map.write().await;
    for id in &refs {
        if let Some(set) = m.get_mut(id) {
            set.remove(&previous.path);
            if set.is_empty() {
                m.remove(id);
            }
        }
    }
}

fn markdown_stem(filename: &str) -> &str {
    filename
        .rsplit_once('.')
        .filter(|(_, extension)| extension.eq_ignore_ascii_case("md"))
        .map_or(filename, |(stem, _)| stem)
}

fn build_entry(
    kind: DocTypeKey,
    path: PathBuf,
    content: &FileContent,
    project_root: &Path,
    work_item_cfg: &crate::config::WorkItemConfig,
    placement: Placement<'_>,
) -> IndexEntry {
    let parsed = frontmatter::parse(&content.bytes);
    let filename = path.file_name().and_then(|s| s.to_str()).unwrap_or("");

    let slug_filename: String = match placement {
        Placement::SetRoot(directory) => directory
            .file_name()
            .and_then(|n| n.to_str())
            .map_or_else(|| filename.to_string(), |n| format!("{n}.md")),
        Placement::Flat | Placement::SetMember(..) => filename.to_string(),
    };

    let (slug_val, work_item_id, identity_key) =
        if matches!(placement, Placement::SetMember(..)) {
            (None, None, None)
        } else if kind.cluster_anchor() {
            let id_slug = corpus::slug::derive_work_item(
                filename,
                work_item_cfg.convention(),
            );
            let slug = id_slug.or_else(|| {
                corpus::slug::derive(kind, filename, work_item_cfg.convention())
            });
            let (shown, identity) = raw_frontmatter_id(&parsed.state)
                .map_or((None, None), |raw| {
                    work_item_identity(raw, work_item_cfg, &path)
                });
            (slug, shown, identity)
        } else {
            (
                corpus::slug::derive(
                    kind,
                    &slug_filename,
                    work_item_cfg.convention(),
                ),
                None,
                None,
            )
        };
    let title_fallback_stem = markdown_stem(&slug_filename);
    let title = frontmatter::title_from(
        &parsed.state,
        &parsed.body,
        title_fallback_stem,
    );
    let body_preview = frontmatter::body_preview_from(&parsed.body);
    let work_item_refs = frontmatter::read_ref_keys(&parsed.state);

    let (state_str, fm_json) = match &parsed.state {
        FrontmatterState::Parsed(m) => {
            let mut o = serde_json::Map::new();
            for (k, v) in m {
                o.insert(k.clone(), v.clone());
            }
            ("parsed".to_string(), serde_json::Value::Object(o))
        }
        FrontmatterState::Absent => {
            ("absent".to_string(), serde_json::Value::Null)
        }
        FrontmatterState::Malformed => {
            ("malformed".to_string(), serde_json::Value::Null)
        }
    };

    let frontmatter_id = non_empty_frontmatter_id(&parsed.state);
    let document_id = document_id_from_path(kind, &path);
    let rel_path = path
        .strip_prefix(project_root)
        .map_or_else(|_| path.clone(), std::path::Path::to_path_buf);
    let set = match placement {
        Placement::Flat => None,
        Placement::SetRoot(set_directory) => Some(SetDocument::root(
            Arc::new(SetContext {
                set_id: set_id_of(&parsed.state, set_directory),
                set_slug: slug_val.clone(),
                set_directory: set_directory.to_path_buf(),
                root_rel_path: rel_path.clone(),
            }),
            filename.to_owned(),
        )),
        Placement::SetMember(context, set_relative_path) => {
            Some(SetDocument::member(context, set_relative_path.to_owned()))
        }
    };

    IndexEntry {
        r#type: kind,
        path,
        rel_path,
        slug: slug_val,
        document_id,
        frontmatter_id,
        draft: work_item_id
            .as_deref()
            .is_some_and(|id| work::draft_id::DraftId::parse(id).is_some()),
        work_item_key: work_item_id
            .as_deref()
            .and_then(|shown| work_item_cfg.key_of(shown)),
        work_item_id,
        identity_key,
        title,
        frontmatter: fm_json,
        frontmatter_state: state_str,
        work_item_refs,
        mtime_ms: content.mtime_ms,
        size: content.size,
        etag: content.etag.clone(),
        body_preview,
        completeness: None,
        linked_count: 0,
        cluster_key: None,
        set,
    }
}

fn publish_document_ids(entries: &mut HashMap<PathBuf, IndexEntry>) {
    let claims = DocumentIdClaims::of(listed(entries.values()));
    for entry in entries.values_mut() {
        entry.document_id = match &entry.set {
            Some(set) if set.role == SetDocumentRole::Root => {
                set.placement.context.set_id.clone()
            }
            Some(_) => entry
                .frontmatter_id
                .clone()
                .unwrap_or_else(|| filename_stem_of(&entry.path)),
            None => claims.uncontested_id_of(entry).unwrap_or_else(|| {
                document_id_from_path(entry.r#type, &entry.path)
            }),
        };
    }
}

/// Who lays claim to each id within a doc type: the documents whose
/// frontmatter gives it, and the one whose path does.
struct DocumentIdClaims {
    claimants: HashMap<(DocTypeKey, String), HashSet<PathBuf>>,
}

impl DocumentIdClaims {
    fn of<'entries>(
        entries: impl Iterator<Item = &'entries IndexEntry>,
    ) -> Self {
        let mut claimants: HashMap<_, HashSet<PathBuf>> = HashMap::new();
        for entry in entries {
            let claimed = entry
                .frontmatter_id
                .clone()
                .into_iter()
                .chain([document_id_from_path(entry.r#type, &entry.path)]);
            for id in claimed {
                claimants
                    .entry((entry.r#type, id))
                    .or_default()
                    .insert(entry.path.clone());
            }
        }
        Self { claimants }
    }

    fn uncontested_id_of(&self, entry: &IndexEntry) -> Option<String> {
        let id = entry.frontmatter_id.clone()?;
        let claimants = self.claimants.get(&(entry.r#type, id.clone()))?;
        (claimants.len() == 1).then_some(id)
    }
}

/// The name a document's path gives it, which no other document of its type
/// has: a set's directory, a draft's place among the drafts, or
/// the filename stem.
fn document_id_from_path(kind: DocTypeKey, path: &Path) -> String {
    let name_of = |path: Option<&Path>| {
        path.and_then(Path::file_name)
            .map(|name| name.to_string_lossy().into_owned())
            .unwrap_or_default()
    };
    let directory = name_of(path.parent());
    if kind.is_set() {
        return directory;
    }
    let stem = filename_stem_of(path);
    match kind.listing() {
        Listing::Flat {
            drafts_subdirectory: Some(drafts),
            ..
        } if directory == drafts => format!("{drafts}/{stem}"),
        _ => stem,
    }
}

fn filename_stem_of(path: &Path) -> String {
    let filename = path
        .file_name()
        .map(|name| name.to_string_lossy().into_owned())
        .unwrap_or_default();
    filename
        .strip_suffix(".md")
        .map_or_else(|| filename.clone(), str::to_owned)
}

/// Two sets of a type sharing an id each give way to their directory name,
/// until no id is shared. Directory names are unique within a doc root, so
/// giving way always settles.
fn settle_set_ids(records: &mut [IndexEntry], assets: &mut [AssetRecord]) {
    let mut claims: Vec<SetIdClaim> = records
        .iter()
        .filter(|entry| entry.is_set_root())
        .filter_map(SetIdClaim::of)
        .collect();
    while SetIdClaim::give_way_where_shared(&mut claims) {}
    let settled: HashMap<PathBuf, Arc<SetContext>> = claims
        .into_iter()
        .filter(|claim| claim.set_id != claim.context.set_id)
        .map(|claim| {
            (
                claim.context.set_directory.clone(),
                Arc::new(SetContext {
                    set_id: claim.set_id,
                    ..SetContext::clone(&claim.context)
                }),
            )
        })
        .collect();
    let placements = records
        .iter_mut()
        .filter_map(|entry| entry.set.as_mut().map(|set| &mut set.placement))
        .chain(assets.iter_mut().map(|asset| &mut asset.placement));
    for placement in placements {
        if let Some(context) = settled.get(&placement.context.set_directory) {
            placement.context = context.clone();
        }
    }
}

struct SetIdClaim {
    kind: DocTypeKey,
    context: Arc<SetContext>,
    directory_name: String,
    set_id: String,
}

impl SetIdClaim {
    fn of(root: &IndexEntry) -> Option<Self> {
        Some(Self {
            kind: root.r#type,
            context: root.set_placement()?.context.clone(),
            directory_name: set_directory_of(root)?,
            set_id: root.set_placement()?.context.set_id.clone(),
        })
    }

    fn give_way_where_shared(claims: &mut [Self]) -> bool {
        let mut holders: HashMap<(DocTypeKey, String), usize> = HashMap::new();
        for claim in claims.iter() {
            *holders
                .entry((claim.kind, claim.set_id.clone()))
                .or_insert(0) += 1;
        }
        let mut gave_way = false;
        for claim in claims.iter_mut() {
            let shared = holders
                .get(&(claim.kind, claim.set_id.clone()))
                .is_some_and(|count| *count > 1);
            if shared && claim.set_id != claim.directory_name {
                claim.set_id.clone_from(&claim.directory_name);
                gave_way = true;
            }
        }
        gave_way
    }
}

async fn hand_on_refreshed(
    before: Option<IndexEntry>,
    after: Option<IndexEntry>,
    sink: &dyn ChangeSink,
) {
    let unchanged = match (&before, &after) {
        (Some(was), Some(now)) => was.has_same_content_as(now),
        (None, None) => true,
        _ => false,
    };
    if !unchanged {
        sink.changed(&IndexDiff {
            documents: vec![Change { before, after }],
            assets: Vec::new(),
        })
        .await;
    }
}

fn set_directory_of(entry: &IndexEntry) -> Option<String> {
    entry
        .set_placement()?
        .context
        .set_directory
        .file_name()?
        .to_str()
        .map(str::to_owned)
}

fn raw_frontmatter_id(state: &FrontmatterState) -> Option<&str> {
    match state {
        FrontmatterState::Parsed(map) => map.get("id").and_then(|v| v.as_str()),
        _ => None,
    }
}

fn non_empty_frontmatter_id(state: &FrontmatterState) -> Option<String> {
    raw_frontmatter_id(state)
        .filter(|id| !id.is_empty())
        .map(str::to_owned)
}

fn identity_key_of_entry(entry: &IndexEntry) -> Option<String> {
    entry.identity_key.clone()
}

fn linkage_address_of(
    entry: &IndexEntry,
    ids: &dyn corpus::LinkageIds,
) -> Option<LinkageAddress> {
    LinkageAddress::of_document(
        entry.r#type,
        entry.frontmatter_id.as_deref(),
        entry.path.to_str()?,
        ids,
    )
}

#[cfg(test)]
mod identity_key_tests {
    use super::*;
    use crate::config::scheme_for_test;
    use crate::config::WorkItemConfig;

    fn cfg_numeric() -> WorkItemConfig {
        WorkItemConfig::default_numeric()
    }

    fn cfg_project(code: &str) -> WorkItemConfig {
        WorkItemConfig::new(scheme_for_test(
            "{project}-{number:04d}",
            Some(code),
        ))
    }

    #[test]
    fn identity_keys_of_pads_bare_numeric_under_default_pattern() {
        let cfg = cfg_numeric();
        let raw = vec!["42".to_string(), "0007".to_string()];
        assert_eq!(identity_keys_of(raw, &cfg), vec!["0042", "0007"]);
    }

    #[test]
    fn identity_keys_of_prefixes_default_project_under_project_pattern() {
        let cfg = cfg_project("PROJ");
        let raw = vec!["42".to_string()];
        assert_eq!(identity_keys_of(raw, &cfg), vec!["PROJ-0042"]);
    }

    #[test]
    fn identity_keys_of_drops_prefixed_input_under_default_pattern() {
        let cfg = cfg_numeric();
        let raw = vec!["PROJ-0042".to_string()];
        assert_eq!(identity_keys_of(raw, &cfg), Vec::<String>::new());
    }

    #[test]
    fn identity_keys_of_dedups_after_canonicalisation() {
        let cfg = cfg_numeric();
        let raw = vec!["42".to_string(), "0042".to_string()];
        assert_eq!(identity_keys_of(raw, &cfg), vec!["0042"]);
    }

    #[test]
    fn identity_keys_of_drops_malformed_input() {
        let cfg = cfg_numeric();
        let raw = vec![
            "not-a-valid-id".to_string(),
            String::new(),
            "42-foo".to_string(),
            "PROJ-".to_string(),
            "-0042".to_string(),
        ];
        assert_eq!(identity_keys_of(raw, &cfg), Vec::<String>::new());
    }

    #[test]
    fn identity_keys_of_drop_a_foreign_key_under_a_keyless_pattern() {
        let cfg = cfg_numeric();
        let cases: &[(&str, Option<&str>)] = &[
            ("PROJ-0042", None),
            ("FOO-1", None),
            ("Web2-7", None),
            ("42-foo", None),
            ("PROJ-", None),
            ("-0042", None),
            ("PROJ--0042", None),
            ("PROJ-0042-x", None),
            ("", None),
        ];
        for (input, expected) in cases {
            let got = identity_keys_of(vec![(*input).to_string()], &cfg);
            let got_first = got.first().map(String::as_str);
            assert_eq!(got_first, *expected, "input={input}");
        }
    }
}

#[cfg(test)]
mod served_rel_path_tests {
    use super::*;
    use crate::test_support::entry_for_test;

    fn entry_with_backslashed_path() -> IndexEntry {
        let mut entry = entry_for_test(DocTypeKey::PLANS, "foo", 0, "Foo");
        entry.rel_path = PathBuf::from(r"meta\plans\foo.md");
        entry
    }

    #[test]
    fn a_listed_document_serves_a_forward_slashed_path() {
        let served =
            serde_json::to_value(entry_with_backslashed_path()).unwrap();
        assert_eq!(served["relPath"], "meta/plans/foo.md");
    }

    #[test]
    fn a_latest_preview_breaks_ties_on_the_served_path() {
        let entry = entry_with_backslashed_path();
        let preview = LatestPreview::from_entry(&entry, entry.mtime_ms);
        assert_eq!(preview.rel_path, "meta/plans/foo.md");
    }
}

#[cfg(test)]
mod document_id_tests {
    use super::*;
    use crate::config::WorkItemConfig;
    use crate::file_driver::LocalFileDriver;
    use crate::test_support::RecordingSink;
    use std::sync::Arc;

    const DIRS: [(&str, &str); 4] = [
        ("work", "meta/work"),
        ("plans", "meta/plans"),
        ("research_topics", "meta/research/topics"),
        (
            "research_design_inventories",
            "meta/research/design-inventories",
        ),
    ];

    async fn entry_at(path: &str, content: &str) -> IndexEntry {
        let tmp = tempfile::tempdir().unwrap();
        let root = tmp.path().canonicalize().unwrap();
        let mut dirs = HashMap::new();
        for (path_key, dir) in DIRS {
            std::fs::create_dir_all(root.join(dir)).unwrap();
            dirs.insert(path_key.to_string(), root.join(dir));
        }
        let file = root.join(path);
        std::fs::create_dir_all(file.parent().unwrap()).unwrap();
        std::fs::write(&file, content).unwrap();
        let driver: Arc<dyn FileDriver> = Arc::new(LocalFileDriver::new(
            &crate::test_support::assembled_catalogue(),
            &dirs,
            vec![],
            vec![],
        ));
        let cfg = Arc::new(WorkItemConfig::default_numeric());
        let idx = Indexer::build(
            driver,
            crate::test_support::assembled_catalogue(),
            root,
            cfg,
        )
        .await
        .unwrap();
        idx.get(&file).await.expect("indexed")
    }

    async fn id_of_document_at(path: &str, content: &str) -> String {
        entry_at(path, content).await.document_id
    }

    #[tokio::test]
    async fn a_topic_research_set_carries_its_manifest_id() {
        let id = id_of_document_at(
            "meta/research/topics/prompt-caching/manifest.md",
            "---\nid: \"prompt-caching\"\n---\n",
        )
        .await;
        assert_eq!(id, "prompt-caching");
    }

    #[tokio::test]
    async fn a_design_inventory_carries_its_directory_name_as_id() {
        let id = id_of_document_at(
            "meta/research/design-inventories/\
             2026-05-06-135214-current-app/inventory.md",
            "---\nid: \"2026-05-06-135214-current-app\"\n---\n",
        )
        .await;
        assert_eq!(id, "2026-05-06-135214-current-app");
    }

    async fn set_wire_fields_of(
        path: &str,
        content: &str,
    ) -> (serde_json::Value, serde_json::Value) {
        let wire = serde_json::to_value(entry_at(path, content).await).unwrap();
        (wire["setId"].clone(), wire["setRelativePath"].clone())
    }

    #[tokio::test]
    async fn a_set_root_carries_its_set_id_and_set_relative_path() {
        let fields = set_wire_fields_of(
            "meta/research/topics/caching-dir/manifest.md",
            "---\nid: \"prompt-caching\"\n---\n",
        )
        .await;
        assert_eq!(
            fields,
            (
                serde_json::json!("prompt-caching"),
                serde_json::json!("manifest.md")
            )
        );
    }

    #[tokio::test]
    async fn a_set_root_without_an_id_takes_its_directory_as_set_id() {
        let fields = set_wire_fields_of(
            "meta/research/design-inventories/2026-05-06-app/inventory.md",
            "---\ntitle: \"App\"\n---\n",
        )
        .await;
        assert_eq!(
            fields,
            (
                serde_json::json!("2026-05-06-app"),
                serde_json::json!("inventory.md")
            )
        );
    }

    #[tokio::test]
    async fn a_malformed_set_root_takes_its_directory_as_set_id() {
        let (set_id, _) = set_wire_fields_of(
            "meta/research/topics/caching-dir/manifest.md",
            "---\nid: [\"unclosed\n---\n",
        )
        .await;
        assert_eq!(set_id, serde_json::json!("caching-dir"));
    }

    #[tokio::test]
    async fn a_document_outside_a_set_has_null_set_fields() {
        let fields = set_wire_fields_of(
            "meta/plans/2026-01-01-foo.md",
            "---\nid: \"foo\"\n---\n",
        )
        .await;
        assert_eq!(fields, (serde_json::Value::Null, serde_json::Value::Null));
    }

    #[tokio::test]
    async fn a_plan_without_an_id_carries_its_filename_stem() {
        let id = id_of_document_at(
            "meta/plans/2026-01-01-foo.md",
            "---\ntitle: \"Foo\"\n---\n",
        )
        .await;
        assert_eq!(id, "2026-01-01-foo");
    }

    #[tokio::test]
    async fn a_plan_with_an_empty_id_carries_its_filename_stem() {
        let id = id_of_document_at(
            "meta/plans/2026-01-01-foo.md",
            "---\nid: \"\"\n---\n",
        )
        .await;
        assert_eq!(id, "2026-01-01-foo");
    }

    #[tokio::test]
    async fn a_plan_with_an_unquoted_numeric_id_carries_its_filename_stem() {
        let id = id_of_document_at(
            "meta/plans/2026-01-01-foo.md",
            "---\nid: 42\n---\n",
        )
        .await;
        assert_eq!(id, "2026-01-01-foo");
    }

    #[tokio::test]
    async fn a_plan_with_malformed_frontmatter_carries_its_filename_stem() {
        let entry = entry_at(
            "meta/plans/2026-01-01-foo.md",
            "---\nid: [\"unclosed\n---\n",
        )
        .await;
        assert_eq!(entry.frontmatter_state, "malformed");
        assert_eq!(entry.document_id, "2026-01-01-foo");
    }

    #[tokio::test]
    async fn a_work_item_carries_its_raw_frontmatter_id_even_when_its_work_item_id_is_rejected(
    ) {
        let entry =
            entry_at("meta/work/0042-foo.md", "---\nid: \"42\"\n---\n").await;
        assert_eq!(entry.document_id, "42");
        assert_eq!(entry.work_item_id, None);
    }

    #[test]
    fn an_entry_goes_by_its_path_until_its_id_is_found_uncontested() {
        let entry = build_entry(
            DocTypeKey::PLANS,
            PathBuf::from("/repo/meta/plans/2026-01-01-foo.md"),
            &FileContent {
                bytes: b"---\nid: \"foo-plan\"\n---\n".to_vec(),
                etag: "sha256-x".into(),
                mtime_ms: 0,
                size: 0,
            },
            Path::new("/repo"),
            &WorkItemConfig::default_numeric(),
            Placement::Flat,
        );

        assert_eq!(entry.document_id, "2026-01-01-foo");
        assert_eq!(entry.frontmatter_id.as_deref(), Some("foo-plan"));
    }

    struct Corpus {
        _tmp: tempfile::TempDir,
        root: PathBuf,
        indexer: Indexer,
    }

    impl Corpus {
        async fn of(documents: &[(&str, &str)]) -> Self {
            let tmp = tempfile::tempdir().unwrap();
            let root = tmp.path().canonicalize().unwrap();
            let mut dirs = HashMap::new();
            for (path_key, dir) in DIRS {
                std::fs::create_dir_all(root.join(dir)).unwrap();
                dirs.insert(path_key.to_string(), root.join(dir));
            }
            for (path, content) in documents {
                let file = root.join(path);
                std::fs::create_dir_all(file.parent().unwrap()).unwrap();
                std::fs::write(&file, content).unwrap();
            }
            let driver: Arc<dyn FileDriver> = Arc::new(LocalFileDriver::new(
                &crate::test_support::assembled_catalogue(),
                &dirs,
                vec![],
                vec![],
            ));
            let cfg = Arc::new(WorkItemConfig::default_numeric());
            let indexer = Indexer::build(
                driver,
                crate::test_support::assembled_catalogue(),
                root.clone(),
                cfg,
            )
            .await
            .unwrap();
            Self {
                _tmp: tmp,
                root,
                indexer,
            }
        }

        async fn id_at(&self, path: &str) -> String {
            self.indexer
                .get(&self.root.join(path))
                .await
                .expect("indexed")
                .document_id
        }

        async fn ids_of_sets(
            &self,
            set_roots: &[&str],
        ) -> Vec<(String, String)> {
            let mut ids = Vec::new();
            for set_root in set_roots {
                let root = self
                    .indexer
                    .get(&self.root.join(set_root))
                    .await
                    .expect("indexed");
                let set_id = root
                    .set_placement()
                    .expect("a set root")
                    .context
                    .set_id
                    .clone();
                ids.push((root.document_id, set_id));
            }
            ids
        }

        async fn rewrite(&self, path: &str, content: &str) {
            let file = self.root.join(path);
            std::fs::write(&file, content).unwrap();
            self.indexer
                .refresh_one(&file, &RecordingSink::default())
                .await
                .unwrap();
        }

        async fn delete(&self, path: &str) {
            let file = self.root.join(path);
            std::fs::remove_file(&file).unwrap();
            self.indexer
                .refresh_one(&file, &RecordingSink::default())
                .await
                .unwrap();
        }
    }

    const FIRST_INVENTORY: &str =
        "meta/research/design-inventories/2026-01-01-a/inventory.md";
    const SECOND_INVENTORY: &str =
        "meta/research/design-inventories/2026-01-02-b/inventory.md";
    const SHARED_ID: &str = "---\nid: \"inventory\"\n---\n";

    struct PermitWitness {
        rescan_lock: Arc<Semaphore>,
        seen: std::sync::Mutex<Vec<(usize, usize)>>,
    }

    impl ChangeSink for PermitWitness {
        fn changed<'a>(
            &'a self,
            diff: &'a IndexDiff,
        ) -> std::pin::Pin<Box<dyn std::future::Future<Output = ()> + Send + 'a>>
        {
            self.seen.lock().unwrap().push((
                diff.documents.len(),
                self.rescan_lock.available_permits(),
            ));
            Box::pin(std::future::ready(()))
        }
    }

    #[tokio::test]
    async fn refreshing_a_document_hands_its_change_on_under_the_rescan_permit()
    {
        let plan = "meta/plans/2026-01-01-a.md";
        let corpus = Corpus::of(&[(plan, "---\ntitle: A\n---\n")]).await;
        let witness = PermitWitness {
            rescan_lock: corpus.indexer.rescan_lock(),
            seen: std::sync::Mutex::new(Vec::new()),
        };
        let file = corpus.root.join(plan);
        std::fs::write(&file, "---\ntitle: B\n---\n").unwrap();

        corpus.indexer.refresh_one(&file, &witness).await.unwrap();

        assert_eq!(*witness.seen.lock().unwrap(), vec![(1, 0)]);
    }

    #[tokio::test]
    async fn plans_sharing_an_id_carry_their_filename_stems() {
        let corpus = Corpus::of(&[
            ("meta/plans/2026-01-01-a.md", "---\nid: \"plan\"\n---\n"),
            ("meta/plans/2026-01-02-b.md", "---\nid: \"plan\"\n---\n"),
        ])
        .await;

        assert_eq!(
            corpus.id_at("meta/plans/2026-01-01-a.md").await,
            "2026-01-01-a"
        );
        assert_eq!(
            corpus.id_at("meta/plans/2026-01-02-b.md").await,
            "2026-01-02-b"
        );
    }

    #[tokio::test]
    async fn inventories_sharing_an_id_carry_their_directory_names() {
        let corpus = Corpus::of(&[
            (FIRST_INVENTORY, SHARED_ID),
            (SECOND_INVENTORY, SHARED_ID),
        ])
        .await;

        assert_eq!(corpus.id_at(FIRST_INVENTORY).await, "2026-01-01-a",);
        assert_eq!(corpus.id_at(SECOND_INVENTORY).await, "2026-01-02-b",);
    }

    fn topic_root(directory: &str) -> String {
        format!("meta/research/topics/{directory}/manifest.md")
    }

    fn both(id: &str) -> (String, String) {
        (id.to_owned(), id.to_owned())
    }

    #[tokio::test]
    async fn a_set_whose_id_is_another_sets_directory_name_gives_way() {
        let (foo, bar) = (topic_root("foo"), topic_root("bar"));
        let corpus = Corpus::of(&[
            (&foo, "---\ntitle: Foo\n---\n"),
            (&bar, "---\nid: \"foo\"\n---\n"),
        ])
        .await;

        assert_eq!(
            corpus.ids_of_sets(&[&foo, &bar]).await,
            vec![both("foo"), both("bar")]
        );
    }

    #[tokio::test]
    async fn a_directory_name_taken_on_giving_way_also_gives_way() {
        let (a, b, c) = (topic_root("a"), topic_root("b"), topic_root("c"));
        let corpus = Corpus::of(&[
            (&a, "---\nid: \"dup\"\n---\n"),
            (&b, "---\nid: \"dup\"\n---\n"),
            (&c, "---\nid: \"a\"\n---\n"),
        ])
        .await;

        assert_eq!(
            corpus.ids_of_sets(&[&a, &b, &c]).await,
            vec![both("a"), both("b"), both("c")]
        );
    }

    #[tokio::test]
    async fn a_research_set_without_an_id_carries_its_directory_name() {
        let corpus = Corpus::of(&[(
            "meta/research/topics/prompt-caching/manifest.md",
            "---\ntitle: \"Prompt caching\"\n---\n",
        )])
        .await;

        assert_eq!(
            corpus
                .id_at("meta/research/topics/prompt-caching/manifest.md")
                .await,
            "prompt-caching",
        );
    }

    #[tokio::test]
    async fn an_id_that_is_another_sets_directory_name_is_withheld() {
        let corpus = Corpus::of(&[
            (
                "meta/research/topics/2025-agents/manifest.md",
                "---\nid: \"agents\"\n---\n",
            ),
            (
                "meta/research/topics/agents/manifest.md",
                "---\ntitle: \"Agents\"\n---\n",
            ),
        ])
        .await;

        assert_eq!(
            corpus
                .id_at("meta/research/topics/2025-agents/manifest.md")
                .await,
            "2025-agents",
        );
        assert_eq!(
            corpus
                .id_at("meta/research/topics/agents/manifest.md")
                .await,
            "agents",
        );
    }

    #[tokio::test]
    async fn an_id_that_is_another_documents_filename_stem_is_withheld() {
        let corpus = Corpus::of(&[
            ("meta/plans/2026-02-02-bar.md", "---\nid: \"foo\"\n---\n"),
            ("meta/plans/foo.md", "---\ntitle: \"Foo\"\n---\n"),
        ])
        .await;

        assert_eq!(
            corpus.id_at("meta/plans/2026-02-02-bar.md").await,
            "2026-02-02-bar",
        );
        assert_eq!(corpus.id_at("meta/plans/foo.md").await, "foo");
    }

    #[tokio::test]
    async fn a_draft_is_told_apart_from_the_work_item_it_was_copied_from() {
        let content = "---\nid: \"0042\"\n---\n";
        let corpus = Corpus::of(&[
            ("meta/work/0042-login.md", content),
            ("meta/work/drafts/0042-login.md", content),
        ])
        .await;

        assert_eq!(corpus.id_at("meta/work/0042-login.md").await, "0042-login");
        assert_eq!(
            corpus.id_at("meta/work/drafts/0042-login.md").await,
            "drafts/0042-login",
        );
    }

    #[tokio::test]
    async fn documents_of_different_types_may_share_an_id() {
        let corpus = Corpus::of(&[
            ("meta/plans/2026-01-01-foo.md", "---\nid: \"foo\"\n---\n"),
            (
                "meta/research/topics/foo/manifest.md",
                "---\nid: \"foo\"\n---\n",
            ),
        ])
        .await;

        assert_eq!(corpus.id_at("meta/plans/2026-01-01-foo.md").await, "foo",);
        assert_eq!(
            corpus.id_at("meta/research/topics/foo/manifest.md").await,
            "foo",
        );
    }

    #[tokio::test]
    async fn giving_one_of_two_documents_its_own_id_restores_the_others() {
        let corpus = Corpus::of(&[
            (FIRST_INVENTORY, SHARED_ID),
            (SECOND_INVENTORY, SHARED_ID),
        ])
        .await;

        corpus
            .rewrite(SECOND_INVENTORY, "---\nid: \"2026-01-02-b\"\n---\n")
            .await;

        assert_eq!(corpus.id_at(FIRST_INVENTORY).await, "inventory",);
        assert_eq!(corpus.id_at(SECOND_INVENTORY).await, "2026-01-02-b",);
    }

    #[tokio::test]
    async fn copying_a_documents_id_onto_another_withdraws_it_from_both() {
        let corpus = Corpus::of(&[
            ("meta/plans/2026-01-01-a.md", "---\nid: \"plan\"\n---\n"),
            ("meta/plans/2026-01-02-b.md", "---\nid: \"b\"\n---\n"),
        ])
        .await;

        corpus
            .rewrite("meta/plans/2026-01-02-b.md", "---\nid: \"plan\"\n---\n")
            .await;

        assert_eq!(
            corpus.id_at("meta/plans/2026-01-01-a.md").await,
            "2026-01-01-a"
        );
        assert_eq!(
            corpus.id_at("meta/plans/2026-01-02-b.md").await,
            "2026-01-02-b"
        );
    }

    #[tokio::test]
    async fn deleting_one_of_two_documents_sharing_an_id_restores_the_others() {
        let corpus = Corpus::of(&[
            (FIRST_INVENTORY, SHARED_ID),
            (SECOND_INVENTORY, SHARED_ID),
        ])
        .await;

        corpus.delete(SECOND_INVENTORY).await;

        assert_eq!(corpus.id_at(FIRST_INVENTORY).await, "inventory",);
    }
}

#[cfg(test)]
mod identity_join_tests {
    use super::*;
    use crate::clusters::{compute_clusters_with_backfill, ClusterContext};
    use crate::config::{scheme_for_test, WorkItemConfig};
    use crate::file_driver::LocalFileDriver;
    use crate::test_support::RecordingSink;
    use std::sync::Arc;

    const DIRS: [(&str, &str); 3] = [
        ("work", "meta/work"),
        ("plans", "meta/plans"),
        ("review_work", "meta/reviews/work"),
    ];

    async fn index_under(
        root: &Path,
        pattern: &str,
        key: Option<&str>,
        files: &[(&str, &str)],
    ) -> Indexer {
        let mut dirs = HashMap::new();
        for (path_key, dir) in DIRS {
            std::fs::create_dir_all(root.join(dir)).unwrap();
            dirs.insert(path_key.to_string(), root.join(dir));
        }
        for (path, content) in files {
            std::fs::write(root.join(path), content).unwrap();
        }
        let driver: Arc<dyn FileDriver> = Arc::new(LocalFileDriver::new(
            &crate::test_support::assembled_catalogue(),
            &dirs,
            vec![],
            vec![],
        ));
        let cfg = WorkItemConfig::new(scheme_for_test(pattern, key));
        Indexer::build(
            driver,
            crate::test_support::assembled_catalogue(),
            root.to_path_buf(),
            Arc::new(cfg),
        )
        .await
        .unwrap()
    }

    async fn entry_at(idx: &Indexer, root: &Path, path: &str) -> IndexEntry {
        idx.get(&root.join(path)).await.expect("indexed")
    }

    #[tokio::test]
    async fn a_shared_identity_key_goes_to_the_lower_path_and_passes_on() {
        let tmp = tempfile::tempdir().unwrap();
        let root = tmp.path().canonicalize().unwrap();
        let lower = "meta/work/PP-0500-y.md";
        let higher = "meta/work/pp-0500-x.md";
        let idx = index_under(
            &root,
            "{key}-{number:04d}",
            Some("PP"),
            &[
                (higher, "---\nid: pp-0500\n---\n"),
                (lower, "---\nid: PP-0500\n---\n"),
            ],
        )
        .await;
        let snapshot = idx.work_item_by_identity_key_snapshot().await;
        assert_eq!(snapshot.get("PP-0500"), Some(&root.join(lower)));

        std::fs::remove_file(root.join(lower)).unwrap();
        idx.refresh_one(&root.join(lower), &RecordingSink::default())
            .await
            .unwrap();

        let snapshot = idx.work_item_by_identity_key_snapshot().await;
        assert_eq!(snapshot.get("PP-0500"), Some(&root.join(higher)));
    }

    #[tokio::test]
    async fn a_review_by_identity_key_follows_the_key_to_its_next_holder() {
        let tmp = tempfile::tempdir().unwrap();
        let root = tmp.path().canonicalize().unwrap();
        let lower = "meta/work/PP-0500-y.md";
        let higher = "meta/work/pp-0500-x.md";
        let idx = index_under(
            &root,
            "{key}-{number:04d}",
            Some("PP"),
            &[
                (higher, "---\nid: pp-0500\n---\n"),
                (lower, "---\nid: PP-0500\n---\n"),
                (
                    "meta/reviews/work/PP-0500-review-1.md",
                    "---\ntarget: \"work-item:PP-0500\"\n---\n",
                ),
            ],
        )
        .await;

        std::fs::remove_file(root.join(lower)).unwrap();
        idx.refresh_one(&root.join(lower), &RecordingSink::default())
            .await
            .unwrap();

        assert_eq!(idx.reviews_by_target(&root.join(lower)).await.len(), 0);
        assert_eq!(idx.reviews_by_target(&root.join(higher)).await.len(), 1);
    }

    #[tokio::test]
    async fn a_review_by_identity_key_moves_to_a_new_lower_holder() {
        let tmp = tempfile::tempdir().unwrap();
        let root = tmp.path().canonicalize().unwrap();
        let lower = "meta/work/PP-0500-y.md";
        let higher = "meta/work/pp-0500-x.md";
        let idx = index_under(
            &root,
            "{key}-{number:04d}",
            Some("PP"),
            &[
                (higher, "---\nid: pp-0500\n---\n"),
                (
                    "meta/reviews/work/PP-0500-review-1.md",
                    "---\ntarget: \"work-item:PP-0500\"\n---\n",
                ),
            ],
        )
        .await;

        std::fs::write(root.join(lower), "---\nid: PP-0500\n---\n").unwrap();
        idx.refresh_one(&root.join(lower), &RecordingSink::default())
            .await
            .unwrap();

        assert_eq!(idx.reviews_by_target(&root.join(higher)).await.len(), 0);
        assert_eq!(idx.reviews_by_target(&root.join(lower)).await.len(), 1);
    }

    async fn cluster_keys(
        idx: &Indexer,
        root: &Path,
        paths: &[&str],
    ) -> Vec<Option<String>> {
        let snapshot = idx.documents_excluding_members().await;
        let by_id = idx.work_item_by_identity_key_snapshot().await;
        let plans = idx.documents_by_address_snapshot().await;
        let work_item_cfg = idx.work_item_cfg();
        let ctx = ClusterContext::from_entries(
            &snapshot,
            &by_id,
            &plans,
            idx.project_root(),
            &work_item_cfg,
        );
        let (_, _, keys) = compute_clusters_with_backfill(&snapshot, &ctx);
        let mut found = Vec::new();
        for path in paths {
            let entry = entry_at(idx, root, path).await;
            found.push(keys.get(&entry.path).cloned().flatten());
        }
        found
    }

    const PP_0500: (&str, &str) = (
        "meta/work/pp-0500-x.md",
        "---\nid: pp-0500\ntitle: X\n---\n",
    );

    #[tokio::test]
    async fn a_lower_case_key_filename_belongs_to_the_configured_key() {
        let tmp = tempfile::tempdir().unwrap();
        let idx = index_under(
            tmp.path(),
            "{key}-{number:04d}",
            Some("PP"),
            &[PP_0500],
        )
        .await;

        let entry = entry_at(&idx, tmp.path(), PP_0500.0).await;

        assert_eq!(entry.slug.as_deref(), Some("x"));
        assert_eq!(
            idx.work_item_by_identity_key_snapshot()
                .await
                .get("PP-0500"),
            Some(&entry.path)
        );
    }

    #[tokio::test]
    async fn the_served_work_item_id_is_the_id_as_written() {
        let tmp = tempfile::tempdir().unwrap();
        let idx = index_under(
            tmp.path(),
            "{key}-{number:04d}",
            Some("PP"),
            &[PP_0500],
        )
        .await;

        let entry = entry_at(&idx, tmp.path(), PP_0500.0).await;

        assert_eq!(entry.work_item_id.as_deref(), Some("pp-0500"));
        assert_eq!(
            extract_facet_value(&entry, "project").as_deref(),
            Some("PP")
        );
    }

    #[tokio::test]
    async fn the_served_cluster_key_is_the_canonical_identity() {
        let tmp = tempfile::tempdir().unwrap();
        let plan = (
            "meta/plans/2026-01-01-x.md",
            "---\ntitle: P\nparent: \"work-item:pp-0500\"\n---\n",
        );
        let idx = index_under(
            tmp.path(),
            "{key}-{number:04d}",
            Some("PP"),
            &[PP_0500, plan],
        )
        .await;

        assert_eq!(
            cluster_keys(&idx, tmp.path(), &[PP_0500.0, plan.0]).await,
            vec![Some("PP-0500".to_owned()), Some("PP-0500".to_owned())]
        );
    }

    #[tokio::test]
    async fn a_rescan_that_changes_nothing_keeps_each_entrys_cluster_facts() {
        let tmp = tempfile::tempdir().unwrap();
        let plan = (
            "meta/plans/2026-01-01-x.md",
            "---\ntitle: P\nparent: \"work-item:pp-0500\"\n---\n",
        );
        let idx = index_under(
            tmp.path(),
            "{key}-{number:04d}",
            Some("PP"),
            &[PP_0500, plan],
        )
        .await;
        crate::clusters::recompute_clusters(&idx, &RwLock::new(Vec::new()))
            .await;
        let clustered = entry_at(&idx, tmp.path(), plan.0).await;

        idx.rescan_with_diff(&RecordingSink::default())
            .await
            .unwrap();

        let rescanned = entry_at(&idx, tmp.path(), plan.0).await;
        assert!(clustered.completeness.is_some());
        assert_eq!(
            (
                rescanned.completeness,
                rescanned.cluster_key,
                rescanned.linked_count
            ),
            (
                clustered.completeness,
                clustered.cluster_key,
                clustered.linked_count
            )
        );
    }

    #[tokio::test]
    async fn a_work_item_under_another_key_gets_a_slug() {
        let tmp = tempfile::tempdir().unwrap();
        let item = ("meta/work/XY-0400-foo.md", "---\nid: XY-0400\n---\n");
        let idx =
            index_under(tmp.path(), "{key}-{number:04d}", Some("PP"), &[item])
                .await;

        let entry = entry_at(&idx, tmp.path(), item.0).await;

        assert_eq!(entry.slug.as_deref(), Some("foo"));
    }

    #[tokio::test]
    async fn an_untrusted_corpus_serves_no_work_item_ids_and_says_why() {
        let tmp = tempfile::tempdir().unwrap();
        let root = tmp.path().canonicalize().unwrap();
        let off_pattern = ("meta/work/0042-x.md", "---\nid: \"42\"\n---\n");
        let in_shape = ("meta/work/0043-y.md", "---\nid: \"0043\"\n---\n");
        let idx =
            index_under(&root, "{number:04d}", None, &[off_pattern, in_shape])
                .await;

        let entry = entry_at(&idx, &root, in_shape.0).await;

        assert_eq!(entry.work_item_id, None);
        assert_eq!(entry.identity_key, None);
        assert!(
            idx.untrusted_corpus_problem().is_some_and(|problem| problem
                .starts_with(
                    "E_REKEY_REQUIRED: 1 work item is not under the ID"
                )
                && problem.contains("meta/work/0042-x.md")),
            "{:?}",
            idx.untrusted_corpus_problem()
        );
    }

    #[tokio::test]
    async fn fixing_the_corpus_restores_its_ids_on_refresh() {
        let tmp = tempfile::tempdir().unwrap();
        let root = tmp.path().canonicalize().unwrap();
        let off_pattern = ("meta/work/0042-x.md", "---\nid: \"42\"\n---\n");
        let in_shape = ("meta/work/0043-y.md", "---\nid: \"0043\"\n---\n");
        let idx =
            index_under(&root, "{number:04d}", None, &[off_pattern, in_shape])
                .await;

        std::fs::write(root.join(off_pattern.0), "---\nid: \"0042\"\n---\n")
            .unwrap();
        idx.refresh_one(&root.join(off_pattern.0), &RecordingSink::default())
            .await
            .unwrap();

        assert_eq!(idx.untrusted_corpus_problem(), None);
        assert_eq!(
            entry_at(&idx, &root, in_shape.0)
                .await
                .work_item_id
                .as_deref(),
            Some("0043")
        );
        assert_eq!(
            entry_at(&idx, &root, off_pattern.0)
                .await
                .work_item_id
                .as_deref(),
            Some("0042")
        );
    }

    #[tokio::test]
    async fn a_malformed_item_takes_every_items_ids_away() {
        let tmp = tempfile::tempdir().unwrap();
        let root = tmp.path().canonicalize().unwrap();
        let item = ("meta/work/0043-y.md", "---\nid: \"0043\"\n---\n");
        let idx = index_under(&root, "{number:04d}", None, &[item]).await;
        let slugless = root.join("meta/work/0400.md");

        std::fs::write(&slugless, "---\nid: \"0400\"\n---\n").unwrap();
        idx.refresh_one(&slugless, &RecordingSink::default())
            .await
            .unwrap();

        assert!(
            idx.untrusted_corpus_problem().is_some_and(|problem| problem
                .starts_with("E_WORK_ITEM_MALFORMED: meta/work/0400.md")),
            "{:?}",
            idx.untrusted_corpus_problem()
        );
        assert_eq!(entry_at(&idx, &root, item.0).await.work_item_id, None);
    }

    struct FailingOneRead {
        inner: LocalFileDriver,
        failing: std::sync::Mutex<Option<PathBuf>>,
    }

    impl FailingOneRead {
        fn fail_next_read_of(&self, path: PathBuf) {
            *self.failing.lock().unwrap() = Some(path);
        }
    }

    impl FileDriver for FailingOneRead {
        fn list(
            &self,
            kind: DocTypeKey,
        ) -> std::pin::Pin<
            Box<
                dyn std::future::Future<
                        Output = Result<Vec<PathBuf>, FileDriverError>,
                    > + Send
                    + '_,
            >,
        > {
            self.inner.list(kind)
        }

        fn list_sets(
            &self,
            kind: DocTypeKey,
        ) -> std::pin::Pin<
            Box<
                dyn std::future::Future<
                        Output = Result<
                            Vec<crate::file_driver::SetListing>,
                            FileDriverError,
                        >,
                    > + Send
                    + '_,
            >,
        > {
            self.inner.list_sets(kind)
        }

        fn read(
            &self,
            path: &Path,
        ) -> std::pin::Pin<
            Box<
                dyn std::future::Future<
                        Output = Result<FileContent, FileDriverError>,
                    > + Send
                    + '_,
            >,
        > {
            let mut failing = self.failing.lock().unwrap();
            if failing.as_deref() == Some(path) {
                *failing = None;
                let path = path.to_path_buf();
                return Box::pin(async move {
                    Err(FileDriverError::Io {
                        path,
                        source: std::io::Error::other("transient"),
                    })
                });
            }
            self.inner.read(path)
        }

        fn write_frontmatter(
            &self,
            path: &Path,
            patch: crate::file_driver::FrontmatterPatch,
            if_match: &str,
            on_committed: Box<dyn FnOnce(&Path) + Send>,
        ) -> std::pin::Pin<
            Box<
                dyn std::future::Future<
                        Output = Result<FileContent, FileDriverError>,
                    > + Send
                    + '_,
            >,
        > {
            self.inner
                .write_frontmatter(path, patch, if_match, on_committed)
        }

        fn kind_for_canonical_path(&self, path: &Path) -> Option<DocTypeKey> {
            self.inner.kind_for_canonical_path(path)
        }

        fn lies_in_a_set_doc_root(&self, canonical_path: &Path) -> bool {
            self.inner.lies_in_a_set_doc_root(canonical_path)
        }
    }

    #[tokio::test]
    async fn a_rescan_that_fails_after_trust_flips_is_retried_on_the_next_refresh(
    ) {
        let tmp = tempfile::tempdir().unwrap();
        let root = tmp.path().canonicalize().unwrap();
        let item = ("meta/work/0043-y.md", "---\nid: \"0043\"\n---\n");
        let plan = ("meta/plans/a-plan.md", "---\ntitle: P\n---\n");
        let mut dirs = HashMap::new();
        for (path_key, dir) in DIRS {
            std::fs::create_dir_all(root.join(dir)).unwrap();
            dirs.insert(path_key.to_string(), root.join(dir));
        }
        for (path, content) in [item, plan] {
            std::fs::write(root.join(path), content).unwrap();
        }
        let driver = Arc::new(FailingOneRead {
            inner: LocalFileDriver::new(
                &crate::test_support::assembled_catalogue(),
                &dirs,
                vec![],
                vec![],
            ),
            failing: std::sync::Mutex::new(None),
        });
        let cfg = WorkItemConfig::new(scheme_for_test("{number:04d}", None));
        let idx = Indexer::build(
            driver.clone(),
            crate::test_support::assembled_catalogue(),
            root.clone(),
            Arc::new(cfg),
        )
        .await
        .unwrap();
        let slugless = root.join("meta/work/0400.md");
        std::fs::write(&slugless, "---\nid: \"0400\"\n---\n").unwrap();

        driver.fail_next_read_of(root.join(plan.0));
        assert!(idx
            .refresh_one(&slugless, &RecordingSink::default())
            .await
            .is_err());
        idx.refresh_one(&slugless, &RecordingSink::default())
            .await
            .unwrap();

        assert!(idx.untrusted_corpus_problem().is_some());
        assert_eq!(entry_at(&idx, &root, item.0).await.work_item_id, None);
    }

    #[tokio::test]
    async fn a_work_item_that_is_not_utf8_takes_every_items_ids_away() {
        let tmp = tempfile::tempdir().unwrap();
        let root = tmp.path().canonicalize().unwrap();
        let item = ("meta/work/0043-y.md", "---\nid: \"0043\"\n---\n");
        let idx = index_under(&root, "{number:04d}", None, &[item]).await;
        let undecodable = root.join("meta/work/0400-cafe.md");

        std::fs::write(
            &undecodable,
            b"---\nid: \"0400\"\ntitle: Caf\xe9\n---\n",
        )
        .unwrap();
        idx.refresh_one(&undecodable, &RecordingSink::default())
            .await
            .unwrap();

        assert_eq!(
            idx.untrusted_corpus_problem().as_deref(),
            Some(
                "E_WORK_ITEM_MALFORMED: meta/work/0400-cafe.md is not UTF-8 \
                 text. Re-save it as UTF-8, or move it out of the work \
                 directory"
            )
        );
        assert_eq!(entry_at(&idx, &root, item.0).await.work_item_id, None);
    }

    #[tokio::test]
    async fn an_items_filename_id_and_references_share_one_identity_key() {
        let cases = [
            (
                "{key}-{number:04d}",
                Some("PROJ"),
                "PROJ-1-short.md",
                "PROJ-0001",
                "PROJ-1",
            ),
            (
                "{key}_{number:04d}",
                Some("PP"),
                "PP_0042-x.md",
                "PP_0042",
                "pp_42",
            ),
            ("v{number:03d}", None, "v001-x.md", "v001", "v1"),
            (
                "{key}-{number:04d}",
                Some("PP"),
                "XY-0400-x.md",
                "XY-0400",
                "xy-400",
            ),
            (
                "{key}-{number:04d}",
                Some("PROJ"),
                "0042-legacy.md",
                "PROJ-0042",
                "PROJ-42",
            ),
        ];
        for (pattern, key, filename, id, reference) in cases {
            let tmp = tempfile::tempdir().unwrap();
            let item_path = format!("meta/work/{filename}");
            let item = format!("---\nid: \"{id}\"\n---\n");
            let by_reference = format!(
                "---\ntitle: R\nparent: \"work-item:{reference}\"\n---\n"
            );
            let by_path =
                format!("---\ntitle: P\nparent: \"{item_path}\"\n---\n");
            let idx = index_under(
                tmp.path(),
                pattern,
                key,
                &[
                    (&item_path, &item),
                    ("meta/plans/2026-01-01-r.md", &by_reference),
                    ("meta/plans/2026-01-02-p.md", &by_path),
                ],
            )
            .await;

            let keys = cluster_keys(
                &idx,
                tmp.path(),
                &[
                    &item_path,
                    "meta/plans/2026-01-01-r.md",
                    "meta/plans/2026-01-02-p.md",
                ],
            )
            .await;

            assert!(keys[0].is_some(), "{filename}: {keys:?}");
            assert!(keys.iter().all(|k| k == &keys[0]), "{filename}: {keys:?}");
        }
    }

    #[tokio::test]
    async fn a_dated_slug_keeps_words_that_look_like_ids() {
        let tmp = tempfile::tempdir().unwrap();
        let plan = ("meta/plans/2026-10-29-iso-8601-dates.md", "---\n---\n");
        let review = (
            "meta/reviews/work/2026-10-29-XY-0400-foo-review-1.md",
            "---\n---\n",
        );
        let idx = index_under(
            tmp.path(),
            "{key}-{number:04d}",
            Some("PP"),
            &[plan, review],
        )
        .await;

        assert_eq!(
            entry_at(&idx, tmp.path(), plan.0).await.slug.as_deref(),
            Some("iso-8601-dates")
        );
        assert_eq!(
            entry_at(&idx, tmp.path(), review.0).await.slug.as_deref(),
            Some("XY-0400-foo")
        );
    }

    #[tokio::test]
    async fn a_dated_slug_strips_the_configured_key_in_any_case() {
        let tmp = tempfile::tempdir().unwrap();
        let plan = ("meta/plans/2026-10-29-pp-0400-foo.md", "---\n---\n");
        let idx =
            index_under(tmp.path(), "{key}-{number:04d}", Some("PP"), &[plan])
                .await;

        assert_eq!(
            entry_at(&idx, tmp.path(), plan.0).await.slug.as_deref(),
            Some("foo")
        );
    }

    #[tokio::test]
    async fn every_spelling_of_an_item_joins_its_cluster() {
        let tmp = tempfile::tempdir().unwrap();
        let files = [
            ("meta/work/PP-42-a.md", "---\nid: PP-0042\n---\n"),
            (
                "meta/plans/2026-01-01-a.md",
                "---\nparent: \"work-item:PP-42\"\n---\n",
            ),
            (
                "meta/plans/2026-01-02-b.md",
                "---\nparent: \"work-item:PP-0042\"\n---\n",
            ),
            PP_0500,
            (
                "meta/plans/2026-01-03-c.md",
                "---\nparent: \"work-item:PP-0500\"\n---\n",
            ),
            (
                "meta/plans/2026-01-04-d.md",
                "---\nparent: \"meta/work/pp-0500-x.md\"\n---\n",
            ),
        ];
        let idx =
            index_under(tmp.path(), "{key}-{number:04d}", Some("PP"), &files)
                .await;

        let keys =
            cluster_keys(&idx, tmp.path(), &files.map(|(path, _)| path)).await;

        let pp_42 = Some("PP-0042".to_owned());
        let pp_500 = Some("PP-0500".to_owned());
        assert_eq!(
            keys,
            vec![
                pp_42.clone(),
                pp_42.clone(),
                pp_42,
                pp_500.clone(),
                pp_500.clone(),
                pp_500
            ]
        );
    }

    #[tokio::test]
    async fn a_free_text_parent_forms_no_cluster_under_tracker() {
        let tmp = tempfile::tempdir().unwrap();
        let plan = ("meta/plans/2026-01-01-a.md", "---\nparent: TBD\n---\n");
        let idx = index_under(tmp.path(), "{tracker}", None, &[plan]).await;

        assert_eq!(cluster_keys(&idx, tmp.path(), &[plan.0]).await, vec![None]);
    }

    #[tokio::test]
    async fn a_foreign_key_reference_does_not_join_under_a_keyless_pattern() {
        let tmp = tempfile::tempdir().unwrap();
        let item = ("meta/work/ENG-0042-x.md", "---\nid: ENG-0042\n---\n");
        let plan = (
            "meta/plans/2026-01-01-a.md",
            "---\nparent: \"work-item:ENG-42\"\n---\n",
        );
        let idx =
            index_under(tmp.path(), "{number:04d}", None, &[item, plan]).await;

        let keys = cluster_keys(&idx, tmp.path(), &[item.0, plan.0]).await;

        assert_eq!(keys, vec![None; 2]);
    }

    #[tokio::test]
    async fn a_short_reference_clusters_with_its_padded_work_item() {
        let tmp = tempfile::tempdir().unwrap();
        let item = ("meta/work/PROJ-0042-x.md", "---\nid: PROJ-0042\n---\n");
        let plan = (
            "meta/plans/2026-01-01-a.md",
            "---\nparent: \"work-item:PROJ-42\"\n---\n",
        );
        let idx = index_under(
            tmp.path(),
            "{key}-{number:04d}",
            Some("PROJ"),
            &[item, plan],
        )
        .await;

        let keys = cluster_keys(&idx, tmp.path(), &[item.0, plan.0]).await;

        assert_eq!(keys, vec![Some("PROJ-0042".to_owned()); 2]);
    }

    #[tokio::test]
    async fn the_visualiser_indexes_an_upper_case_md_item() {
        let tmp = tempfile::tempdir().unwrap();
        let item = ("meta/work/0400-x.MD", "---\nid: \"0400\"\n---\n");
        let idx = index_under(tmp.path(), "{number:04d}", None, &[item]).await;

        let entry = entry_at(&idx, tmp.path(), item.0).await;

        assert_eq!(entry.r#type, DocTypeKey::WORK_ITEMS);
        assert_eq!(entry.slug.as_deref(), Some("x"));
        assert_eq!(entry.title, "X");
    }

    #[tokio::test]
    async fn a_refreshed_item_keeps_its_identity() {
        let tmp = tempfile::tempdir().unwrap();
        let idx = index_under(
            tmp.path(),
            "{key}-{number:04d}",
            Some("PP"),
            &[PP_0500],
        )
        .await;
        let path = tmp.path().join(PP_0500.0);

        std::fs::write(&path, "---\nid: pp-0500\nparent: PP-500\n---\n")
            .unwrap();
        idx.refresh_one(&path, &RecordingSink::default())
            .await
            .unwrap();

        assert!(idx
            .work_item_by_identity_key_snapshot()
            .await
            .contains_key("PP-0500"));
        assert!(idx.work_item_refs_by_id("PP-0500").await.is_empty());

        std::fs::remove_file(&path).unwrap();
        idx.refresh_one(&path, &RecordingSink::default())
            .await
            .unwrap();

        assert!(!idx
            .work_item_by_identity_key_snapshot()
            .await
            .contains_key("PP-0500"));
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::config::WorkItemConfig;
    use crate::file_driver::LocalFileDriver;
    use crate::test_support::RecordingSink;
    use std::sync::Arc;

    fn adr_0001() -> LinkageAddress {
        LinkageAddress::new("adr", "ADR-0001")
    }

    fn default_work_item_cfg() -> Arc<WorkItemConfig> {
        Arc::new(WorkItemConfig::default_numeric())
    }

    fn seed(
        tmp: &Path,
    ) -> (PathBuf, std::collections::HashMap<String, PathBuf>) {
        let dec = tmp.join("meta/decisions");
        let plans = tmp.join("meta/plans");
        let reviews = tmp.join("meta/reviews/plans");
        let notes = tmp.join("meta/notes");
        for d in [&dec, &plans, &reviews, &notes] {
            std::fs::create_dir_all(d).unwrap();
        }
        std::fs::write(
            dec.join("ADR-0001-foo.md"),
            "---\nadr_id: ADR-0001\ntitle: Foo\n---\n# Body\n",
        )
        .unwrap();
        std::fs::write(
            plans.join("2026-04-18-hello.md"),
            "---\ntitle: Hello Plan\nstatus: draft\n---\nbody\n",
        )
        .unwrap();
        std::fs::write(
            plans.join("2026-03-22-no-fm.md"),
            "# Ancient plan with no frontmatter\nbody\n",
        )
        .unwrap();
        std::fs::write(
            plans.join("2026-04-01-malformed.md"),
            "---\ntitle: \"unclosed\n---\nbody\n",
        )
        .unwrap();
        std::fs::write(
            reviews.join("2026-04-18-hello-review-1.md"),
            "---\ntarget: \"meta/plans/2026-04-18-hello.md\"\n---\n",
        )
        .unwrap();
        std::fs::write(
            reviews
                .join("2026-03-28-initialise-skill-and-review-pr-ephemeral-migration-review-1.md"),
            "---\ntitle: review\n---\n",
        )
        .unwrap();
        std::fs::write(notes.join("2026-03-30-no-fm.md"), "# A bare note\n")
            .unwrap();

        let mut map = HashMap::new();
        map.insert("decisions".into(), dec);
        map.insert("plans".into(), plans);
        map.insert("review_plans".into(), reviews);
        map.insert("notes".into(), notes);
        (tmp.to_path_buf(), map)
    }

    async fn build_indexer(tmp: &Path) -> Indexer {
        let (root, map) = seed(tmp);
        let driver: Arc<dyn FileDriver> = Arc::new(LocalFileDriver::new(
            &crate::test_support::assembled_catalogue(),
            &map,
            vec![],
            vec![],
        ));
        Indexer::build(
            driver,
            crate::test_support::assembled_catalogue(),
            root,
            default_work_item_cfg(),
        )
        .await
        .unwrap()
    }

    #[tokio::test]
    async fn scan_populates_entries_for_configured_types() {
        let tmp = tempfile::tempdir().unwrap();
        let idx = build_indexer(tmp.path()).await;
        let decisions = idx.all_by_type(DocTypeKey::DECISIONS).await;
        assert_eq!(decisions.len(), 1);
        let plans = idx.all_by_type(DocTypeKey::PLANS).await;
        assert_eq!(plans.len(), 3);
        let reviews = idx.all_by_type(DocTypeKey::PLAN_REVIEWS).await;
        assert_eq!(reviews.len(), 2);
        let notes = idx.all_by_type(DocTypeKey::NOTES).await;
        assert_eq!(notes.len(), 1);
    }

    #[tokio::test]
    async fn counts_by_type_returns_entry_count_per_configured_type() {
        let tmp = tempfile::tempdir().unwrap();
        let idx = build_indexer(tmp.path()).await;
        let counts = idx.counts_by_type().await;
        assert_eq!(counts.get(&DocTypeKey::PLANS).copied().unwrap_or(0), 3);
        assert_eq!(counts.get(&DocTypeKey::DECISIONS).copied().unwrap_or(0), 1);
        assert_eq!(
            counts.get(&DocTypeKey::PLAN_REVIEWS).copied().unwrap_or(0),
            2
        );
        assert_eq!(counts.get(&DocTypeKey::NOTES).copied().unwrap_or(0), 1);
        assert!(!counts.contains_key(&DocTypeKey::TEMPLATES));
    }

    #[tokio::test]
    async fn etag_is_content_hash() {
        let tmp = tempfile::tempdir().unwrap();
        let idx = build_indexer(tmp.path()).await;
        let decs = idx.all_by_type(DocTypeKey::DECISIONS).await;
        let adr = &decs[0];
        let bytes = std::fs::read(&adr.path).unwrap();
        let expected = crate::file_driver::etag_of(&bytes);
        assert_eq!(adr.etag, expected);
    }

    #[tokio::test]
    async fn frontmatter_state_distinguishes_absent_malformed_parsed() {
        let tmp = tempfile::tempdir().unwrap();
        let idx = build_indexer(tmp.path()).await;
        let plans = idx.all_by_type(DocTypeKey::PLANS).await;
        let by_name: HashMap<String, IndexEntry> = plans
            .into_iter()
            .map(|e| {
                (e.path.file_name().unwrap().to_string_lossy().to_string(), e)
            })
            .collect();
        assert_eq!(by_name["2026-04-18-hello.md"].frontmatter_state, "parsed");
        assert_eq!(by_name["2026-03-22-no-fm.md"].frontmatter_state, "absent");
        assert_eq!(
            by_name["2026-04-01-malformed.md"].frontmatter_state,
            "malformed"
        );
    }

    #[tokio::test]
    async fn slug_stripped_per_type_and_review_suffix_edge_case() {
        let tmp = tempfile::tempdir().unwrap();
        let idx = build_indexer(tmp.path()).await;
        let revs = idx.all_by_type(DocTypeKey::PLAN_REVIEWS).await;
        let slugs: Vec<String> =
            revs.iter().filter_map(|e| e.slug.clone()).collect();
        assert!(slugs.contains(&"hello".to_string()));
        assert!(
            slugs.contains(
                &"initialise-skill-and-review-pr-ephemeral-migration"
                    .to_string()
            ),
            "internal -review- must be preserved in slug; got {slugs:?}",
        );
    }

    #[tokio::test]
    async fn title_fallback_to_first_h1_when_fm_absent() {
        let tmp = tempfile::tempdir().unwrap();
        let idx = build_indexer(tmp.path()).await;
        let notes = idx.all_by_type(DocTypeKey::NOTES).await;
        assert_eq!(notes.len(), 1);
        assert_eq!(notes[0].title, "A bare note");
    }

    #[tokio::test]
    async fn a_decision_is_found_at_its_linkage_address() {
        let tmp = tempfile::tempdir().unwrap();
        let idx = build_indexer(tmp.path()).await;
        let adr = idx.document_at(&adr_0001()).await.unwrap();
        assert_eq!(adr.r#type, DocTypeKey::DECISIONS);
    }

    #[tokio::test]
    async fn rescan_picks_up_filesystem_mutations() {
        let tmp = tempfile::tempdir().unwrap();
        let idx = build_indexer(tmp.path()).await;
        let before = idx.all_by_type(DocTypeKey::PLANS).await.len();
        std::fs::write(
            tmp.path().join("meta/plans/2026-05-01-new.md"),
            "---\ntitle: New\n---\n",
        )
        .unwrap();
        idx.rescan_with_diff(&RecordingSink::default())
            .await
            .unwrap();
        let after = idx.all_by_type(DocTypeKey::PLANS).await.len();
        assert_eq!(after, before + 1);
    }

    #[tokio::test]
    async fn malformed_entry_is_still_addressable_by_path() {
        let tmp = tempfile::tempdir().unwrap();
        let idx = build_indexer(tmp.path()).await;
        let path = tmp.path().join("meta/plans/2026-04-01-malformed.md");
        let entry =
            idx.get(&path).await.expect("malformed entry still indexed");
        assert_eq!(entry.frontmatter_state, "malformed");
        assert!(entry.etag.starts_with("sha256-"));
    }

    #[tokio::test]
    async fn index_entry_carries_body_preview() {
        let tmp = tempfile::tempdir().unwrap();
        let plans = tmp.path().join("plans");
        std::fs::create_dir_all(&plans).unwrap();
        std::fs::write(
            plans.join("2026-04-25-foo.md"),
            "---\ntitle: Foo\n---\n# Foo\n\nFirst paragraph of the body.\n",
        )
        .unwrap();

        let mut paths = std::collections::HashMap::new();
        paths.insert("plans".to_string(), plans);
        let driver: Arc<dyn FileDriver> =
            Arc::new(crate::file_driver::LocalFileDriver::new(
                &crate::test_support::assembled_catalogue(),
                &paths,
                vec![],
                vec![],
            ));
        let idx = Indexer::build(
            driver,
            crate::test_support::assembled_catalogue(),
            tmp.path().to_path_buf(),
            default_work_item_cfg(),
        )
        .await
        .unwrap();
        let entries = idx.documents_excluding_members().await;
        let foo = entries.iter().find(|e| e.title == "Foo").unwrap();
        assert_eq!(foo.body_preview, "First paragraph of the body.");
    }

    #[tokio::test]
    async fn library_aggregates_returns_counts_and_latest_per_type() {
        let tmp = tempfile::tempdir().unwrap();
        let idx = build_indexer(tmp.path()).await;
        let agg = idx.library_aggregates(&Selection::new()).await;
        let plans =
            agg.per_type.get(&DocTypeKey::PLANS).expect("plans present");
        assert_eq!(plans.count, 3);
        assert_eq!(plans.filtered_count, 3);
        assert!(plans.latest.is_some());
        let decisions = agg.per_type.get(&DocTypeKey::DECISIONS).unwrap();
        assert_eq!(decisions.count, 1);
        assert!(decisions.latest.is_some());
    }

    #[tokio::test]
    async fn library_aggregates_returns_empty_map_for_empty_index() {
        let tmp = tempfile::tempdir().unwrap();
        let map = HashMap::new();
        let driver: Arc<dyn FileDriver> = Arc::new(LocalFileDriver::new(
            &crate::test_support::assembled_catalogue(),
            &map,
            vec![],
            vec![],
        ));
        let idx = Indexer::build(
            driver,
            crate::test_support::assembled_catalogue(),
            tmp.path().to_path_buf(),
            default_work_item_cfg(),
        )
        .await
        .unwrap();
        let agg = idx.library_aggregates(&Selection::new()).await;
        assert!(agg.per_type.is_empty());
    }

    #[tokio::test]
    async fn library_aggregates_status_facet_skips_non_parsed_frontmatter() {
        let tmp = tempfile::tempdir().unwrap();
        let idx = build_indexer(tmp.path()).await;
        let agg = idx.library_aggregates(&Selection::new()).await;
        let plans = agg.per_type.get(&DocTypeKey::PLANS).unwrap();
        let status_options = plans.facet_options.get("status").unwrap();
        // Only the "draft" plan has parsed frontmatter with a status — the
        // malformed and absent plans contribute nothing.
        assert_eq!(status_options.get("draft").copied(), Some(1));
        assert_eq!(status_options.len(), 1);
    }

    #[tokio::test]
    async fn library_aggregates_filtered_count_reflects_selection() {
        let tmp = tempfile::tempdir().unwrap();
        let idx = build_indexer(tmp.path()).await;
        let mut sel: Selection = HashMap::new();
        sel.insert(
            DocTypeKey::PLANS,
            HashMap::from([("status".to_string(), vec!["draft".to_string()])]),
        );
        let agg = idx.library_aggregates(&sel).await;
        let plans = agg.per_type.get(&DocTypeKey::PLANS).unwrap();
        assert_eq!(plans.count, 3);
        assert_eq!(plans.filtered_count, 1);
    }

    #[tokio::test]
    async fn library_aggregates_empty_options_array_disables_facet_filter() {
        let tmp = tempfile::tempdir().unwrap();
        let idx = build_indexer(tmp.path()).await;
        let mut sel: Selection = HashMap::new();
        sel.insert(
            DocTypeKey::PLANS,
            HashMap::from([("status".to_string(), vec![])]),
        );
        let agg = idx.library_aggregates(&sel).await;
        let plans = agg.per_type.get(&DocTypeKey::PLANS).unwrap();
        assert_eq!(plans.filtered_count, plans.count);
    }

    #[test]
    fn facets_for_returns_expected_facets() {
        assert_eq!(
            facets_for(DocTypeKey::DECISIONS),
            &["status", "clusterSlug"]
        );
        assert_eq!(
            facets_for(DocTypeKey::WORK_ITEMS),
            &["status", "project", "clusterSlug"]
        );
        assert!(facets_for(DocTypeKey::TEMPLATES).is_empty());
    }

    #[test]
    fn every_built_in_doc_type_declares_its_facets() {
        let declared: Vec<(&str, Vec<&str>)> =
            crate::test_support::assembled_catalogue()
                .doc_types()
                .iter()
                .map(|kind| (kind.wire_token(), facets_for(*kind)))
                .collect();
        let status_and_cluster = vec!["status", "clusterSlug"];
        let expected: Vec<(&str, Vec<&str>)> = vec![
            ("decisions", status_and_cluster.clone()),
            ("work-items", vec!["status", "project", "clusterSlug"]),
            ("plans", status_and_cluster.clone()),
            ("codebase-research", status_and_cluster.clone()),
            ("plan-reviews", status_and_cluster.clone()),
            ("pr-reviews", status_and_cluster.clone()),
            ("work-item-reviews", status_and_cluster.clone()),
            ("validations", status_and_cluster.clone()),
            ("notes", status_and_cluster.clone()),
            ("pr-descriptions", status_and_cluster.clone()),
            ("design-gaps", status_and_cluster.clone()),
            ("design-inventories", status_and_cluster.clone()),
            ("topic-research", status_and_cluster.clone()),
            ("root-cause-analyses", status_and_cluster.clone()),
            ("templates", vec![]),
        ];
        assert_eq!(declared, expected);
    }

    fn key_served(
        id: &str,
        pattern: &str,
        key: Option<&str>,
    ) -> Option<String> {
        let text = format!("---\ntitle: T\nid: \"{id}\"\n---\n");
        build_entry(
            DocTypeKey::WORK_ITEMS,
            PathBuf::from(format!("/repo/meta/work/{id}-x.md")),
            &crate::file_driver::FileContent {
                bytes: text.as_bytes().to_vec(),
                etag: "etag".into(),
                mtime_ms: 0,
                size: text.len() as u64,
            },
            Path::new("/repo"),
            &crate::config::WorkItemConfig::new(
                crate::config::scheme_for_test(pattern, key),
            ),
            Placement::Flat,
        )
        .work_item_key
    }

    #[test]
    fn the_served_key_is_the_one_the_id_holds() {
        assert_eq!(
            key_served("PROJ-0042", "{key}-{number:04d}", Some("OTHER")),
            Some("PROJ".to_string())
        );
        assert_eq!(
            key_served("PP_0042", "{key}_{number:04d}", Some("PP")),
            Some("PP".to_string())
        );
        assert_eq!(
            key_served("0042-PP", "{number:04d}-{key}", Some("XY")),
            Some("PP".to_string())
        );
        assert_eq!(
            key_served("ENG-7", "{tracker}", None),
            Some("ENG".to_string())
        );
    }

    #[test]
    fn the_served_key_folds_case_as_links_and_the_cli_do() {
        assert_eq!(
            key_served("pp-0042", "{key}-{number:04d}", Some("PP")),
            Some("PP".to_string())
        );
        assert_eq!(
            key_served("proj-0042", "{key}-{number:04d}", Some("PP")),
            Some("PROJ".to_string())
        );
        assert_eq!(
            key_served("eng-7", "{tracker}", None),
            Some("ENG".to_string())
        );
    }

    #[test]
    fn a_prefixless_id_is_served_under_the_configured_key() {
        assert_eq!(
            key_served("0042", "{key}-{number:04d}", Some("FALLBACK")),
            Some("FALLBACK".to_string())
        );
    }

    #[test]
    fn no_key_is_served_for_an_id_without_one() {
        assert_eq!(key_served("-0042", "{key}-{number:04d}", Some("PP")), None);
        assert_eq!(key_served("draft-k7mq3x", "{tracker}", None), None);
    }

    #[test]
    fn the_project_facet_is_the_served_key() {
        let entry = IndexEntry {
            work_item_key: Some("PP".to_string()),
            ..sample_entry_with_work_item("PP_0042")
        };
        assert_eq!(
            extract_facet_value(&entry, "project"),
            Some("PP".to_string())
        );
    }

    #[test]
    fn extract_facet_value_project_returns_none_when_work_item_id_is_none() {
        let entry = sample_entry_without_work_item();
        assert_eq!(extract_facet_value(&entry, "project"), None);
    }

    #[test]
    fn entry_matches_all_returns_true_when_selection_absent() {
        let entry = sample_entry_without_work_item();
        assert!(entry_matches_all(&entry, None));
    }

    #[test]
    fn entry_matches_all_empty_options_is_no_filter() {
        let entry = sample_entry_without_work_item();
        let sel: HashMap<String, Vec<String>> =
            HashMap::from([("status".to_string(), vec![])]);
        assert!(entry_matches_all(&entry, Some(&sel)));
    }

    #[test]
    fn entry_matches_all_except_skips_named_facet() {
        let entry = sample_entry_without_work_item();
        let sel: HashMap<String, Vec<String>> = HashMap::from([(
            "status".to_string(),
            vec!["does-not-match".to_string()],
        )]);
        // entry_matches_all would reject it
        assert!(!entry_matches_all(&entry, Some(&sel)));
        // entry_matches_all_except("status") skips the rejecting facet
        assert!(entry_matches_all_except(&entry, Some(&sel), "status"));
    }

    fn sample_entry_with_work_item(work_item_id: &str) -> IndexEntry {
        IndexEntry {
            r#type: DocTypeKey::WORK_ITEMS,
            path: PathBuf::from("/tmp/x.md"),
            rel_path: PathBuf::from("x.md"),
            slug: None,
            document_id: "x".into(),
            frontmatter_id: None,
            work_item_id: Some(work_item_id.to_string()),
            work_item_key: None,
            identity_key: Some(work_item_id.to_string()),
            draft: false,
            title: "Sample".into(),
            frontmatter: serde_json::Value::Null,
            frontmatter_state: "absent".into(),
            work_item_refs: vec![],
            mtime_ms: 0,
            size: 0,
            etag: String::new(),
            body_preview: String::new(),
            completeness: None,
            linked_count: 0,
            cluster_key: None,
            set: None,
        }
    }

    fn sample_entry_without_work_item() -> IndexEntry {
        IndexEntry {
            r#type: DocTypeKey::DECISIONS,
            path: PathBuf::from("/tmp/x.md"),
            rel_path: PathBuf::from("x.md"),
            slug: None,
            document_id: "x".into(),
            frontmatter_id: None,
            work_item_id: None,
            work_item_key: None,
            identity_key: None,
            draft: false,
            title: "Sample".into(),
            frontmatter: serde_json::Value::Null,
            frontmatter_state: "absent".into(),
            work_item_refs: vec![],
            mtime_ms: 0,
            size: 0,
            etag: String::new(),
            body_preview: String::new(),
            completeness: None,
            linked_count: 0,
            cluster_key: None,
            set: None,
        }
    }

    #[tokio::test]
    async fn design_inventories_index_root_and_screenshots() {
        let tmp = tempfile::tempdir().unwrap();
        let inv_root = tmp.path().join("meta/research/design-inventories");
        let inv1 = inv_root.join("2026-05-06-140608-foo");
        let inv2 = inv_root.join("2026-05-06-135214-bar");
        let skip_tmp = inv_root.join(".2026-05-06-200000-inflight.tmp");
        for d in [&inv1, &inv2, &skip_tmp] {
            std::fs::create_dir_all(d).unwrap();
        }
        std::fs::write(
            inv1.join("inventory.md"),
            "---\ntitle: Foo Inventory\nstatus: accepted\n---\n# body\n",
        )
        .unwrap();
        std::fs::write(
            inv2.join("inventory.md"),
            "---\ntitle: Bar Inventory\n---\n# body\n",
        )
        .unwrap();
        // Dot-prefixed in-flight dir should be ignored even with an inventory.md.
        std::fs::write(skip_tmp.join("inventory.md"), "---\n---\n").unwrap();
        // A subdirectory missing inventory.md should be ignored.
        std::fs::create_dir_all(inv_root.join("2026-05-06-empty")).unwrap();
        std::fs::create_dir_all(inv1.join("screenshots")).unwrap();
        std::fs::write(inv1.join("screenshots/home.png"), "png").unwrap();
        std::fs::write(inv1.join("notes.txt"), "notes").unwrap();

        let mut map = HashMap::new();
        map.insert("research_design_inventories".to_string(), inv_root);
        let driver: Arc<dyn FileDriver> = Arc::new(LocalFileDriver::new(
            &crate::test_support::assembled_catalogue(),
            &map,
            vec![],
            vec![],
        ));
        let idx = Indexer::build(
            driver,
            crate::test_support::assembled_catalogue(),
            tmp.path().to_path_buf(),
            default_work_item_cfg(),
        )
        .await
        .unwrap();

        let entries = idx.all_by_type(DocTypeKey::DESIGN_INVENTORIES).await;
        let titles: Vec<&str> =
            entries.iter().map(|e| e.title.as_str()).collect();
        assert!(titles.contains(&"Foo Inventory"), "got {titles:?}");
        assert!(titles.contains(&"Bar Inventory"), "got {titles:?}");
        assert_eq!(entries.len(), 2);

        // Slug derived from the parent directory name, not the manifest stem.
        let slugs: Vec<String> =
            entries.iter().filter_map(|e| e.slug.clone()).collect();
        assert!(
            slugs.iter().any(|s| s == "140608-foo"),
            "expected slug derived from parent dir; got {slugs:?}",
        );
        assert!(
            slugs.iter().any(|s| s == "135214-bar"),
            "expected slug derived from parent dir; got {slugs:?}",
        );

        let directory = inv1.canonicalize().unwrap();
        let screenshots: Vec<String> = idx
            .set_assets(&directory)
            .await
            .into_iter()
            .map(|asset| asset.placement.set_relative_path)
            .collect();
        assert_eq!(screenshots, vec!["screenshots/home.png"]);
        assert!(idx.set_members(&directory).await.is_empty());
    }

    #[tokio::test]
    async fn topic_research_indexes_its_root_and_slotted_members() {
        let topics_root = std::path::PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("tests/fixtures/meta/research/topics");
        let project_root = std::path::PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("tests/fixtures/meta");

        let mut map = HashMap::new();
        map.insert("research_topics".to_string(), topics_root.clone());
        let driver: Arc<dyn FileDriver> = Arc::new(LocalFileDriver::new(
            &crate::test_support::assembled_catalogue(),
            &map,
            vec![],
            vec![],
        ));
        let idx = Indexer::build(
            driver,
            crate::test_support::assembled_catalogue(),
            project_root,
            default_work_item_cfg(),
        )
        .await
        .unwrap();

        let entries = idx.all_by_type(DocTypeKey::TOPIC_RESEARCH).await;
        let mut titles: Vec<&str> =
            entries.iter().map(|e| e.title.as_str()).collect();
        titles.sort_unstable();
        assert_eq!(
            titles,
            vec![
                "AC2 Coverage (topic research)",
                "MCP Transport Layer",
                "Model Context Protocol",
                "Prompt caching economics",
            ]
        );
        for entry in &entries {
            assert!(
                entry.rel_path.ends_with("manifest.md"),
                "entry not keyed on manifest.md: {}",
                entry.rel_path.display()
            );
        }

        let caching = topics_root
            .join("prompt-caching-economics")
            .canonicalize()
            .unwrap();
        let members: Vec<(String, String)> = idx
            .set_members(&caching)
            .await
            .into_iter()
            .map(|member| {
                let placement = member.set_placement().unwrap();
                (placement.set_relative_path.clone(), member.title.clone())
            })
            .collect();
        assert_eq!(
            members,
            vec![
                ("findings/01-cost-model.md".into(), "Cost model".into()),
                ("reports/summary.md".into(), "Summary report".into()),
            ]
        );
        assert_eq!(idx.documents_including_members().await.len(), 6);
    }

    // A tripwire for an algorithmic blowup in the scan, not a latency budget.
    // The build measures 713ms on an idle machine; the ceiling sits ~40x above
    // that because the suite runs alongside every other `mise run` task and a
    // loaded host has been measured at 5.4s. Anything quadratic over 2000
    // documents overruns 30s by orders of magnitude, so the headroom costs no
    // sensitivity.
    #[tokio::test]
    async fn scan_2000_files_does_not_blow_up() {
        let tmp = tempfile::tempdir().unwrap();
        let body =
            "---\ntitle: Filler\n---\n".to_string() + &"x".repeat(10 * 1024);

        let dirs = [
            ("decisions", "meta/decisions", "0001"),
            ("plans", "meta/plans", "2026-01-01"),
            ("review_plans", "meta/reviews/plans", "2026-01-01"),
            ("notes", "meta/notes", "2026-01-01"),
        ];
        let mut map = HashMap::new();
        for (key, rel, prefix) in &dirs {
            let dir_path = tmp.path().join(rel);
            std::fs::create_dir_all(&dir_path).unwrap();
            for i in 0..500 {
                let name = format!("{prefix}-filler-{i:04}.md");
                std::fs::write(dir_path.join(name), &body).unwrap();
            }
            map.insert((*key).to_string(), dir_path);
        }

        let driver: Arc<dyn FileDriver> = Arc::new(LocalFileDriver::new(
            &crate::test_support::assembled_catalogue(),
            &map,
            vec![],
            vec![],
        ));
        let start = std::time::Instant::now();
        let idx = Indexer::build(
            driver,
            crate::test_support::assembled_catalogue(),
            tmp.path().to_path_buf(),
            default_work_item_cfg(),
        )
        .await
        .unwrap();
        let elapsed = start.elapsed();

        assert!(
            elapsed < std::time::Duration::from_secs(30),
            "scan took {elapsed:?}, expected < 30 s",
        );
        assert_eq!(idx.documents_excluding_members().await.len(), 2000);
    }
}

#[cfg(test)]
mod refresh_tests {
    use super::*;
    use crate::config::WorkItemConfig;
    use crate::file_driver::{etag_of, LocalFileDriver};
    use crate::test_support::RecordingSink;
    use std::sync::Arc;

    fn adr_0001() -> LinkageAddress {
        LinkageAddress::new("adr", "ADR-0001")
    }

    async fn build_refresh_indexer(tmp: &Path) -> (Indexer, PathBuf) {
        let work = tmp.join("meta/work");
        std::fs::create_dir_all(&work).unwrap();
        std::fs::write(
            work.join("0001-foo.md"),
            "---\nid: \"0001\"\ntitle: Foo\nstatus: todo\n---\n# body\n",
        )
        .unwrap();
        std::fs::write(
            work.join("0002-bar.md"),
            "---\nid: \"0002\"\ntitle: Bar\nstatus: done\n---\n# body\n",
        )
        .unwrap();
        std::fs::write(
            work.join("0003-baz.md"),
            "---\nid: \"0003\"\ntitle: Baz\nstatus: in-progress\n---\n# body\n",
        )
        .unwrap();

        let dec = tmp.join("meta/decisions");
        std::fs::create_dir_all(&dec).unwrap();
        std::fs::write(
            dec.join("ADR-0001-foo.md"),
            "---\nadr_id: ADR-0001\ntitle: Foo Decision\n---\n",
        )
        .unwrap();

        let mut map = HashMap::new();
        map.insert("work".into(), work.clone());
        map.insert("decisions".into(), dec);
        let driver: Arc<dyn FileDriver> = Arc::new(LocalFileDriver::new(
            &crate::test_support::assembled_catalogue(),
            &map,
            vec![],
            vec![],
        ));
        let cfg = Arc::new(WorkItemConfig::default_numeric());
        let idx = Indexer::build(
            driver,
            crate::test_support::assembled_catalogue(),
            tmp.to_path_buf(),
            cfg,
        )
        .await
        .unwrap();
        (idx, work)
    }

    #[tokio::test]
    async fn refresh_one_picks_up_external_edit() {
        let tmp = tempfile::tempdir().unwrap();
        let (idx, work) = build_refresh_indexer(tmp.path()).await;

        // Write a new work item file that didn't exist at build time
        let new_path = work.join("0004-new.md");
        std::fs::write(
            &new_path,
            "---\ntitle: New\nstatus: todo\n---\n# body\n",
        )
        .unwrap();

        let entry = idx
            .refresh_one(&new_path, &RecordingSink::default())
            .await
            .unwrap();
        assert!(
            entry.is_some(),
            "new file should be indexed after refresh_one"
        );
        let entry = entry.unwrap();
        assert_eq!(entry.title, "New");

        let raw = std::fs::read(&new_path).unwrap();
        assert_eq!(entry.etag, etag_of(&raw));

        let work_entries = idx.all_by_type(DocTypeKey::WORK_ITEMS).await;
        assert!(
            work_entries.iter().any(|e| e.title == "New"),
            "all_by_type should include the new entry"
        );
    }

    #[tokio::test]
    async fn refresh_one_updates_etag_on_change() {
        let tmp = tempfile::tempdir().unwrap();
        let (idx, work) = build_refresh_indexer(tmp.path()).await;

        let path = work.join("0001-foo.md");
        let old_entry = idx.get(&path).await.unwrap();

        // Edit the file out-of-band
        std::fs::write(
            &path,
            "---\ntitle: Foo\nstatus: in-progress\n---\n# body\n",
        )
        .unwrap();

        idx.refresh_one(&path, &RecordingSink::default())
            .await
            .unwrap();
        let new_entry = idx.get(&path).await.unwrap();

        assert_ne!(
            new_entry.etag, old_entry.etag,
            "etag must change after file edit"
        );
        let raw = std::fs::read(&path).unwrap();
        assert_eq!(new_entry.etag, etag_of(&raw));
    }

    #[tokio::test]
    async fn refresh_one_removes_deleted_file() {
        let tmp = tempfile::tempdir().unwrap();
        let (idx, work) = build_refresh_indexer(tmp.path()).await;

        let path = work.join("0001-foo.md");
        assert!(
            idx.get(&path).await.is_some(),
            "entry should exist before deletion"
        );

        std::fs::remove_file(&path).unwrap();
        let result = idx
            .refresh_one(&path, &RecordingSink::default())
            .await
            .unwrap();

        assert!(
            result.is_none(),
            "refresh_one should return None for deleted file"
        );
        assert!(
            idx.get(&path).await.is_none(),
            "entry should be gone from index"
        );
        assert!(
            idx.work_item_by_identity_key("0001").await.is_none(),
            "work_item_by_identity_key index must also be cleaned up"
        );
    }

    #[tokio::test]
    async fn refresh_one_does_not_disturb_unrelated_entries() {
        let tmp = tempfile::tempdir().unwrap();
        let (idx, work) = build_refresh_indexer(tmp.path()).await;

        let path1 = work.join("0001-foo.md");
        let path2 = work.join("0002-bar.md");
        let path3 = work.join("0003-baz.md");

        let before2 = idx.get(&path2).await.unwrap();
        let before3 = idx.get(&path3).await.unwrap();

        idx.refresh_one(&path1, &RecordingSink::default())
            .await
            .unwrap();

        let after2 = idx.get(&path2).await.unwrap();
        let after3 = idx.get(&path3).await.unwrap();

        assert_eq!(
            before2.etag, after2.etag,
            "work item 2 etag must not change"
        );
        assert_eq!(
            before2.mtime_ms, after2.mtime_ms,
            "work item 2 mtime must not change"
        );
        assert_eq!(
            before3.etag, after3.etag,
            "work item 3 etag must not change"
        );
    }

    #[tokio::test]
    async fn refresh_one_rebuilds_secondary_indexes_for_work_items_and_decisions(
    ) {
        let tmp = tempfile::tempdir().unwrap();
        let (idx, work) = build_refresh_indexer(tmp.path()).await;

        // Refresh work item #1 — work_item_by_identity_key must still work
        let path1 = work.join("0001-foo.md");
        idx.refresh_one(&path1, &RecordingSink::default())
            .await
            .unwrap();
        assert!(
            idx.work_item_by_identity_key("0001").await.is_some(),
            "work_item_by_identity_key(\"0001\") must still resolve after refresh_one"
        );

        // Refresh ADR-0001 — its address must still resolve
        let adr_path = tmp.path().join("meta/decisions/ADR-0001-foo.md");
        idx.refresh_one(&adr_path, &RecordingSink::default())
            .await
            .unwrap();
        assert!(
            idx.document_at(&adr_0001()).await.is_some(),
            "ADR-0001 must still resolve after refresh_one"
        );
    }

    #[tokio::test]
    async fn refresh_one_serialises_with_concurrent_rescan() {
        use std::sync::Arc as StdArc;
        use tokio::sync::Barrier;

        let tmp = tempfile::tempdir().unwrap();
        let (idx, work) = build_refresh_indexer(tmp.path()).await;
        let idx = StdArc::new(idx);

        let path = work.join("0001-foo.md");
        // Out-of-band edit so refresh_one picks up a different etag
        std::fs::write(&path, "---\ntitle: Foo\nstatus: done\n---\n# body\n")
            .unwrap();
        let expected_etag = etag_of(&std::fs::read(&path).unwrap());

        let barrier = StdArc::new(Barrier::new(2));
        let idx2 = idx.clone();
        let path2 = path.clone();
        let b2 = barrier.clone();
        let rescan_handle = tokio::spawn(async move {
            b2.wait().await;
            idx2.rescan_with_diff(&RecordingSink::default())
                .await
                .unwrap();
        });

        let b3 = barrier.clone();
        let idx3 = idx.clone();
        let refresh_handle = tokio::spawn(async move {
            b3.wait().await;
            idx3.refresh_one(&path2, &RecordingSink::default())
                .await
                .unwrap();
        });

        rescan_handle.await.unwrap();
        refresh_handle.await.unwrap();

        // After both complete, the entry for path must be present
        // (either rescan or refresh_one produced it — both include the edited content)
        let entry = idx
            .get(&path)
            .await
            .expect("entry must exist after concurrent ops");
        // The entry's etag must match the edited file
        assert_eq!(
            entry.etag, expected_etag,
            "final entry must reflect the edited file content"
        );
    }
}

#[cfg(test)]
mod reverse_index_tests {
    use super::*;
    use crate::config::WorkItemConfig;
    use crate::file_driver::LocalFileDriver;
    use crate::test_support::RecordingSink;
    use std::sync::Arc;

    fn plan_at(id: &str) -> LinkageAddress {
        LinkageAddress::new("plan", id)
    }

    async fn index_plans(tmp: &Path, plans: &[(&str, &str)]) -> Indexer {
        let directory = tmp.join("meta/plans");
        std::fs::create_dir_all(&directory).unwrap();
        for (filename, content) in plans {
            std::fs::write(directory.join(filename), content).unwrap();
        }
        let mut map = HashMap::new();
        map.insert("plans".into(), directory);
        let driver: Arc<dyn FileDriver> = Arc::new(LocalFileDriver::new(
            &crate::test_support::assembled_catalogue(),
            &map,
            vec![],
            vec![],
        ));
        Indexer::build(
            driver,
            crate::test_support::assembled_catalogue(),
            tmp.to_path_buf(),
            Arc::new(WorkItemConfig::default_numeric()),
        )
        .await
        .unwrap()
    }

    #[tokio::test]
    async fn a_plan_answers_to_its_frontmatter_id_and_not_its_stem() {
        let tmp = tempfile::tempdir().unwrap();
        let idx = index_plans(
            tmp.path(),
            &[(
                "2026-04-18-foo.md",
                "---\nid: \"the-foo-plan\"\ntitle: Foo\n---\nbody\n",
            )],
        )
        .await;
        assert!(idx.document_at(&plan_at("the-foo-plan")).await.is_some());
        assert!(idx.document_at(&plan_at("2026-04-18-foo")).await.is_none());
    }

    #[tokio::test]
    async fn a_plan_without_a_frontmatter_id_answers_to_its_stem() {
        let tmp = tempfile::tempdir().unwrap();
        let idx = index_plans(
            tmp.path(),
            &[("2026-04-18-foo.md", "---\ntitle: Foo\n---\nbody\n")],
        )
        .await;
        assert!(idx.document_at(&plan_at("2026-04-18-foo")).await.is_some());
    }

    /// Seed a tempdir with one plan and one review whose `target:`
    /// points at the plan. Returns (idx, `plan_path`, `review_path`), with
    /// paths in canonicalised form so they match the indexer's primary
    /// keys directly.
    async fn build_with_plan_and_review(
        tmp: &Path,
    ) -> (Indexer, PathBuf, PathBuf) {
        let plans = tmp.join("meta/plans");
        let reviews = tmp.join("meta/reviews/plans");
        std::fs::create_dir_all(&plans).unwrap();
        std::fs::create_dir_all(&reviews).unwrap();
        let plan = plans.join("2026-04-18-foo.md");
        let review = reviews.join("2026-04-18-foo-review-1.md");
        std::fs::write(&plan, "---\ntitle: Foo Plan\n---\nbody\n").unwrap();
        std::fs::write(
            &review,
            "---\ntarget: \"meta/plans/2026-04-18-foo.md\"\n---\nbody\n",
        )
        .unwrap();
        let mut map = HashMap::new();
        map.insert("plans".into(), plans);
        map.insert("review_plans".into(), reviews);
        let driver: Arc<dyn FileDriver> = Arc::new(LocalFileDriver::new(
            &crate::test_support::assembled_catalogue(),
            &map,
            vec![],
            vec![],
        ));
        let cfg = Arc::new(WorkItemConfig::default_numeric());
        let idx = Indexer::build(
            driver,
            crate::test_support::assembled_catalogue(),
            tmp.to_path_buf(),
            cfg,
        )
        .await
        .unwrap();
        // Canonicalise the paths so callers compare against the
        // indexer's primary key form.
        let plan = std::fs::canonicalize(&plan).unwrap();
        let review = std::fs::canonicalize(&review).unwrap();
        (idx, plan, review)
    }

    #[test]
    fn normalize_absolute_collapses_dot_and_dotdot_lexically() {
        // Cases come from Step 1.0 of the plan.
        assert_eq!(
            normalize_absolute(&PathBuf::from("/a/./b")),
            PathBuf::from("/a/b")
        );
        assert_eq!(
            normalize_absolute(&PathBuf::from("/a/b/../c")),
            PathBuf::from("/a/c")
        );
        // Cannot escape root.
        assert_eq!(
            normalize_absolute(&PathBuf::from("/a/../../b")),
            PathBuf::from("/b")
        );
        assert_eq!(
            normalize_absolute(&PathBuf::from("/a//b")),
            PathBuf::from("/a/b")
        );
        assert_eq!(
            normalize_absolute(&PathBuf::from("/a/b/.")),
            PathBuf::from("/a/b")
        );
    }

    #[tokio::test]
    async fn reviews_by_target_populated_on_initial_scan() {
        let tmp = tempfile::tempdir().unwrap();
        let (idx, plan_path, review_path) =
            build_with_plan_and_review(tmp.path()).await;
        let inbound = idx.reviews_by_target(&plan_path).await;
        assert_eq!(inbound.len(), 1, "expected exactly one inbound review");
        assert_eq!(inbound[0].path, review_path);
    }

    #[tokio::test]
    async fn reviews_by_target_round_trips_via_canonical_root() {
        // tempfile::tempdir on macOS gives /var/folders/... which is a
        // symlink to /private/var/folders/.... Construct with the
        // *non-canonical* form and assert lookups via the canonical
        // form succeed — the discipline canonicalises project_root once.
        let tmp = tempfile::tempdir().unwrap();
        let plans = tmp.path().join("meta/plans");
        let reviews = tmp.path().join("meta/reviews/plans");
        std::fs::create_dir_all(&plans).unwrap();
        std::fs::create_dir_all(&reviews).unwrap();
        std::fs::write(
            plans.join("2026-04-18-foo.md"),
            "---\ntitle: Foo\n---\n",
        )
        .unwrap();
        std::fs::write(
            reviews.join("2026-04-18-foo-review-1.md"),
            "---\ntarget: \"meta/plans/2026-04-18-foo.md\"\n---\n",
        )
        .unwrap();
        let mut map = HashMap::new();
        map.insert("plans".into(), plans);
        map.insert("review_plans".into(), reviews);
        let driver: Arc<dyn FileDriver> = Arc::new(LocalFileDriver::new(
            &crate::test_support::assembled_catalogue(),
            &map,
            vec![],
            vec![],
        ));
        let idx = Indexer::build(
            driver,
            crate::test_support::assembled_catalogue(),
            tmp.path().to_path_buf(),
            Arc::new(WorkItemConfig::default_numeric()),
        )
        .await
        .unwrap();

        // Look up the plan via Indexer::get with the non-canonical path.
        let plan = idx
            .get(&tmp.path().join("meta/plans/2026-04-18-foo.md"))
            .await
            .expect("plan entry should be indexed");
        // Use the entry's stored canonical path as the lookup key.
        let inbound = idx.reviews_by_target(&plan.path).await;
        assert_eq!(inbound.len(), 1, "round-trip via canonical entry path");
    }

    #[tokio::test]
    async fn reviews_by_target_excludes_reviews_without_target_field() {
        let tmp = tempfile::tempdir().unwrap();
        let plans = tmp.path().join("meta/plans");
        let reviews = tmp.path().join("meta/reviews/plans");
        std::fs::create_dir_all(&plans).unwrap();
        std::fs::create_dir_all(&reviews).unwrap();
        std::fs::write(
            plans.join("2026-04-18-foo.md"),
            "---\ntitle: Foo\n---\n",
        )
        .unwrap();
        std::fs::write(
            reviews.join("2026-04-18-foo-review-1.md"),
            "---\ntitle: review with no target\n---\n",
        )
        .unwrap();
        let mut map = HashMap::new();
        map.insert("plans".into(), plans);
        map.insert("review_plans".into(), reviews);
        let driver: Arc<dyn FileDriver> = Arc::new(LocalFileDriver::new(
            &crate::test_support::assembled_catalogue(),
            &map,
            vec![],
            vec![],
        ));
        let idx = Indexer::build(
            driver,
            crate::test_support::assembled_catalogue(),
            tmp.path().to_path_buf(),
            Arc::new(WorkItemConfig::default_numeric()),
        )
        .await
        .unwrap();

        let map_guard = idx.reviews_by_target.read().await;
        assert!(
            map_guard.is_empty(),
            "no reverse-index keys for review without target"
        );
    }

    #[tokio::test]
    async fn reviews_by_target_tolerates_target_pointing_at_missing_file() {
        let tmp = tempfile::tempdir().unwrap();
        let plans = tmp.path().join("meta/plans");
        let reviews = tmp.path().join("meta/reviews/plans");
        std::fs::create_dir_all(&plans).unwrap();
        std::fs::create_dir_all(&reviews).unwrap();
        // Plan does NOT exist; review's target points at it anyway.
        std::fs::write(
            reviews.join("2026-04-18-foo-review-1.md"),
            "---\ntarget: \"meta/plans/never-created.md\"\n---\n",
        )
        .unwrap();
        let mut map = HashMap::new();
        map.insert("plans".into(), plans);
        map.insert("review_plans".into(), reviews);
        let driver: Arc<dyn FileDriver> = Arc::new(LocalFileDriver::new(
            &crate::test_support::assembled_catalogue(),
            &map,
            vec![],
            vec![],
        ));
        let idx = Indexer::build(
            driver,
            crate::test_support::assembled_catalogue(),
            tmp.path().to_path_buf(),
            Arc::new(WorkItemConfig::default_numeric()),
        )
        .await
        .unwrap();

        // Compute the lexical key the way the production code does.
        let project_root = idx.project_root().to_path_buf();
        let key = project_root.join("meta/plans/never-created.md");
        let key = normalize_absolute(&key);
        let inbound = idx.reviews_by_target(&key).await;
        assert_eq!(
            inbound.len(),
            1,
            "reverse index materialises by lexical key even when target file does not exist"
        );
    }

    #[tokio::test]
    async fn reviews_by_target_supports_multiple_reviews_per_target() {
        let tmp = tempfile::tempdir().unwrap();
        let plans = tmp.path().join("meta/plans");
        let reviews = tmp.path().join("meta/reviews/plans");
        std::fs::create_dir_all(&plans).unwrap();
        std::fs::create_dir_all(&reviews).unwrap();
        std::fs::write(
            plans.join("2026-04-18-foo.md"),
            "---\ntitle: Foo\n---\n",
        )
        .unwrap();
        std::fs::write(
            reviews.join("2026-04-18-foo-review-1.md"),
            "---\ntarget: \"meta/plans/2026-04-18-foo.md\"\n---\n",
        )
        .unwrap();
        std::fs::write(
            reviews.join("2026-04-18-foo-review-2.md"),
            "---\ntarget: \"meta/plans/2026-04-18-foo.md\"\n---\n",
        )
        .unwrap();
        let mut map = HashMap::new();
        map.insert("plans".into(), plans.clone());
        map.insert("review_plans".into(), reviews.clone());
        let driver: Arc<dyn FileDriver> = Arc::new(LocalFileDriver::new(
            &crate::test_support::assembled_catalogue(),
            &map,
            vec![],
            vec![],
        ));
        let idx = Indexer::build(
            driver,
            crate::test_support::assembled_catalogue(),
            tmp.path().to_path_buf(),
            Arc::new(WorkItemConfig::default_numeric()),
        )
        .await
        .unwrap();

        let plan_canon =
            std::fs::canonicalize(plans.join("2026-04-18-foo.md")).unwrap();
        let inbound = idx.reviews_by_target(&plan_canon).await;
        assert_eq!(inbound.len(), 2, "both reviews must appear");
        // BTreeSet iteration is path-sorted; review-1 sorts before review-2.
        let names: Vec<String> = inbound
            .iter()
            .map(|e| e.path.file_name().unwrap().to_string_lossy().to_string())
            .collect();
        assert_eq!(
            names,
            vec![
                "2026-04-18-foo-review-1.md".to_string(),
                "2026-04-18-foo-review-2.md".to_string(),
            ],
            "BTreeSet iteration must be lexically ordered"
        );
    }

    #[tokio::test]
    async fn refresh_one_on_unchanged_review_keeps_set_size_one() {
        let tmp = tempfile::tempdir().unwrap();
        let (idx, plan_path, review_path) =
            build_with_plan_and_review(tmp.path()).await;
        // Refresh the review twice without touching its content.
        idx.refresh_one(&review_path, &RecordingSink::default())
            .await
            .unwrap();
        idx.refresh_one(&review_path, &RecordingSink::default())
            .await
            .unwrap();
        let inbound = idx.reviews_by_target(&plan_path).await;
        assert_eq!(inbound.len(), 1, "BTreeSet dedup-by-construction holds");
    }

    #[tokio::test]
    async fn refresh_one_on_renamed_review_with_unchanged_target() {
        let tmp = tempfile::tempdir().unwrap();
        let (idx, plan_path, review_a) =
            build_with_plan_and_review(tmp.path()).await;

        // Move the review (rename to a new path), keeping target the same.
        let review_b = review_a.with_file_name("2026-04-18-foo-review-2.md");
        std::fs::rename(&review_a, &review_b).unwrap();
        // Watcher's typical sequence: refresh_one on new path then on old.
        idx.refresh_one(&review_b, &RecordingSink::default())
            .await
            .unwrap();
        idx.refresh_one(&review_a, &RecordingSink::default())
            .await
            .unwrap();

        let inbound = idx.reviews_by_target(&plan_path).await;
        let paths: Vec<&Path> =
            inbound.iter().map(|e| e.path.as_path()).collect();
        let review_b_canon = std::fs::canonicalize(&review_b).unwrap();
        assert_eq!(
            paths,
            vec![review_b_canon.as_path()],
            "old path must drop, new path must remain"
        );
    }

    #[tokio::test]
    async fn refresh_one_adds_review_to_reverse_index() {
        let tmp = tempfile::tempdir().unwrap();
        // Build with plan only — no review yet.
        let plans = tmp.path().join("meta/plans");
        let reviews = tmp.path().join("meta/reviews/plans");
        std::fs::create_dir_all(&plans).unwrap();
        std::fs::create_dir_all(&reviews).unwrap();
        std::fs::write(
            plans.join("2026-04-18-foo.md"),
            "---\ntitle: Foo\n---\n",
        )
        .unwrap();
        let mut map = HashMap::new();
        map.insert("plans".into(), plans.clone());
        map.insert("review_plans".into(), reviews.clone());
        let driver: Arc<dyn FileDriver> = Arc::new(LocalFileDriver::new(
            &crate::test_support::assembled_catalogue(),
            &map,
            vec![],
            vec![],
        ));
        let idx = Indexer::build(
            driver,
            crate::test_support::assembled_catalogue(),
            tmp.path().to_path_buf(),
            Arc::new(WorkItemConfig::default_numeric()),
        )
        .await
        .unwrap();

        // Now create a review and refresh_one.
        let new_review = reviews.join("2026-04-18-foo-review-1.md");
        std::fs::write(
            &new_review,
            "---\ntarget: \"meta/plans/2026-04-18-foo.md\"\n---\n",
        )
        .unwrap();
        idx.refresh_one(&new_review, &RecordingSink::default())
            .await
            .unwrap();

        let plan_canon =
            std::fs::canonicalize(plans.join("2026-04-18-foo.md")).unwrap();
        let inbound = idx.reviews_by_target(&plan_canon).await;
        assert_eq!(inbound.len(), 1);
    }

    #[tokio::test]
    async fn refresh_one_removes_review_from_reverse_index_on_target_change() {
        let tmp = tempfile::tempdir().unwrap();
        // Two plans + one review initially targeting plan A.
        let plans = tmp.path().join("meta/plans");
        let reviews = tmp.path().join("meta/reviews/plans");
        std::fs::create_dir_all(&plans).unwrap();
        std::fs::create_dir_all(&reviews).unwrap();
        std::fs::write(plans.join("a.md"), "---\ntitle: A\n---\n").unwrap();
        std::fs::write(plans.join("b.md"), "---\ntitle: B\n---\n").unwrap();
        let review = reviews.join("rev-1.md");
        std::fs::write(&review, "---\ntarget: \"meta/plans/a.md\"\n---\n")
            .unwrap();
        let mut map = HashMap::new();
        map.insert("plans".into(), plans.clone());
        map.insert("review_plans".into(), reviews);
        let driver: Arc<dyn FileDriver> = Arc::new(LocalFileDriver::new(
            &crate::test_support::assembled_catalogue(),
            &map,
            vec![],
            vec![],
        ));
        let idx = Indexer::build(
            driver,
            crate::test_support::assembled_catalogue(),
            tmp.path().to_path_buf(),
            Arc::new(WorkItemConfig::default_numeric()),
        )
        .await
        .unwrap();

        let plan_a = std::fs::canonicalize(plans.join("a.md")).unwrap();
        let plan_b = std::fs::canonicalize(plans.join("b.md")).unwrap();

        // Migrate target from A to B.
        std::fs::write(&review, "---\ntarget: \"meta/plans/b.md\"\n---\n")
            .unwrap();
        idx.refresh_one(&review, &RecordingSink::default())
            .await
            .unwrap();

        let inbound_a = idx.reviews_by_target(&plan_a).await;
        let inbound_b = idx.reviews_by_target(&plan_b).await;
        assert!(inbound_a.is_empty(), "stale key under A must be dropped");
        assert_eq!(inbound_b.len(), 1, "new key under B must be present");
    }

    #[tokio::test]
    async fn refresh_one_target_migration_is_atomic_under_single_writer_lock() {
        let tmp = tempfile::tempdir().unwrap();
        let plans = tmp.path().join("meta/plans");
        let reviews = tmp.path().join("meta/reviews/plans");
        std::fs::create_dir_all(&plans).unwrap();
        std::fs::create_dir_all(&reviews).unwrap();
        std::fs::write(plans.join("a.md"), "---\ntitle: A\n---\n").unwrap();
        std::fs::write(plans.join("b.md"), "---\ntitle: B\n---\n").unwrap();
        let review = reviews.join("rev-1.md");
        std::fs::write(&review, "---\ntarget: \"meta/plans/a.md\"\n---\n")
            .unwrap();
        let mut map = HashMap::new();
        map.insert("plans".into(), plans.clone());
        map.insert("review_plans".into(), reviews);
        let driver: Arc<dyn FileDriver> = Arc::new(LocalFileDriver::new(
            &crate::test_support::assembled_catalogue(),
            &map,
            vec![],
            vec![],
        ));
        let idx = Arc::new(
            Indexer::build(
                driver,
                crate::test_support::assembled_catalogue(),
                tmp.path().to_path_buf(),
                Arc::new(WorkItemConfig::default_numeric()),
            )
            .await
            .unwrap(),
        );

        let plan_a = std::fs::canonicalize(plans.join("a.md")).unwrap();
        let plan_b = std::fs::canonicalize(plans.join("b.md")).unwrap();

        // Pre-arm the rendezvous channels.
        let (reached_tx, reached_rx) = tokio::sync::oneshot::channel::<()>();
        let (proceed_tx, proceed_rx) = tokio::sync::oneshot::channel::<()>();
        idx.install_post_secondary_update_hook(PostSecondaryUpdateHook {
            reached: reached_tx,
            proceed: proceed_rx,
        })
        .await;

        // Spawn the writer: migrate the review's target from A → B.
        std::fs::write(&review, "---\ntarget: \"meta/plans/b.md\"\n---\n")
            .unwrap();
        let writer_idx = idx.clone();
        let writer_review = review.clone();
        let writer = tokio::spawn(async move {
            writer_idx
                .refresh_one(&writer_review, &RecordingSink::default())
                .await
                .unwrap();
        });

        // Wait for the writer to reach the post-secondary-update barrier.
        reached_rx.await.expect("writer reached barrier");

        // Spawn the reader. It must block on entries.read() until the
        // writer drops its guard.
        let reader_idx = idx.clone();
        let reader = tokio::spawn(async move {
            let inbound_a = reader_idx.reviews_by_target(&plan_a).await;
            let inbound_b = reader_idx.reviews_by_target(&plan_b).await;
            (inbound_a, inbound_b)
        });

        // Give the reader a moment to attempt entries.read(); it should
        // block. We can't observe the block directly, but if the reader
        // *doesn't* block, it will return the *pre*-update state and
        // the assertion below will fail.
        tokio::time::sleep(std::time::Duration::from_millis(50)).await;

        // Release the writer.
        proceed_tx.send(()).expect("writer awaiting proceed");
        writer.await.unwrap();

        let (inbound_a, inbound_b) = reader.await.unwrap();
        assert!(
            inbound_a.is_empty(),
            "post-migration: A must have no inbound"
        );
        assert_eq!(
            inbound_b.len(),
            1,
            "post-migration: B must have the review"
        );
    }

    #[tokio::test]
    async fn refresh_one_removes_review_from_reverse_index_on_deletion() {
        let tmp = tempfile::tempdir().unwrap();
        let (idx, plan_path, review_path) =
            build_with_plan_and_review(tmp.path()).await;
        std::fs::remove_file(&review_path).unwrap();
        idx.refresh_one(&review_path, &RecordingSink::default())
            .await
            .unwrap();
        let inbound = idx.reviews_by_target(&plan_path).await;
        assert!(
            inbound.is_empty(),
            "reviews_by_target must drop the deleted review"
        );
    }

    #[tokio::test]
    async fn delete_target_plan_with_inbound_reviews() {
        let tmp = tempfile::tempdir().unwrap();
        let plans = tmp.path().join("meta/plans");
        let reviews = tmp.path().join("meta/reviews/plans");
        std::fs::create_dir_all(&plans).unwrap();
        std::fs::create_dir_all(&reviews).unwrap();
        std::fs::write(plans.join("a.md"), "---\ntitle: A\n---\n").unwrap();
        std::fs::write(
            reviews.join("rev-1.md"),
            "---\ntarget: \"meta/plans/a.md\"\n---\n",
        )
        .unwrap();
        std::fs::write(
            reviews.join("rev-2.md"),
            "---\ntarget: \"meta/plans/a.md\"\n---\n",
        )
        .unwrap();
        let mut map = HashMap::new();
        map.insert("plans".into(), plans.clone());
        map.insert("review_plans".into(), reviews.clone());
        let driver: Arc<dyn FileDriver> = Arc::new(LocalFileDriver::new(
            &crate::test_support::assembled_catalogue(),
            &map,
            vec![],
            vec![],
        ));
        let idx = Indexer::build(
            driver,
            crate::test_support::assembled_catalogue(),
            tmp.path().to_path_buf(),
            Arc::new(WorkItemConfig::default_numeric()),
        )
        .await
        .unwrap();

        let plan_a = plans.join("a.md");
        let plan_a_canon = std::fs::canonicalize(&plan_a).unwrap();
        std::fs::remove_file(&plan_a).unwrap();
        idx.refresh_one(&plan_a, &RecordingSink::default())
            .await
            .unwrap();

        // Reviews must still be addressable via the (now-non-existent)
        // canonical plan path — deferred materialisation contract.
        let inbound = idx.reviews_by_target(&plan_a_canon).await;
        assert_eq!(
            inbound.len(),
            2,
            "lexical key survives target-file deletion"
        );
        // Reviews' own entries are unchanged.
        let rev_canon =
            std::fs::canonicalize(reviews.join("rev-1.md")).unwrap();
        assert!(idx.get(&rev_canon).await.is_some());
    }

    #[tokio::test]
    async fn reviews_by_target_survives_full_rescan() {
        let tmp = tempfile::tempdir().unwrap();
        let (idx, plan_path, _review_path) =
            build_with_plan_and_review(tmp.path()).await;
        idx.rescan_with_diff(&RecordingSink::default())
            .await
            .unwrap();
        let inbound = idx.reviews_by_target(&plan_path).await;
        assert_eq!(inbound.len(), 1, "rescan re-populates the reverse index");
    }

    #[tokio::test]
    async fn reviews_by_target_admits_every_target_carrying_doc_type() {
        // Target resolution admits every doc type carrying a `target:`
        // frontmatter key (PlanReviews, WorkItemReviews, PrReviews,
        // Validations), so a PR review pointing at a plan-shaped path is
        // admitted: the parser is intentionally type-agnostic.
        let tmp = tempfile::tempdir().unwrap();
        let plans = tmp.path().join("meta/plans");
        let pr_reviews = tmp.path().join("meta/reviews/prs");
        std::fs::create_dir_all(&plans).unwrap();
        std::fs::create_dir_all(&pr_reviews).unwrap();
        std::fs::write(plans.join("a.md"), "---\ntitle: A\n---\n").unwrap();
        std::fs::write(
            pr_reviews.join("pr-rev.md"),
            "---\ntarget: \"meta/plans/a.md\"\n---\n",
        )
        .unwrap();
        let mut map = HashMap::new();
        map.insert("plans".into(), plans.clone());
        map.insert("review_prs".into(), pr_reviews);
        let driver: Arc<dyn FileDriver> = Arc::new(LocalFileDriver::new(
            &crate::test_support::assembled_catalogue(),
            &map,
            vec![],
            vec![],
        ));
        let idx = Indexer::build(
            driver,
            crate::test_support::assembled_catalogue(),
            tmp.path().to_path_buf(),
            Arc::new(WorkItemConfig::default_numeric()),
        )
        .await
        .unwrap();

        let plan_a = std::fs::canonicalize(plans.join("a.md")).unwrap();
        let inbound = idx.reviews_by_target(&plan_a).await;
        assert_eq!(inbound.len(), 1, "PR-review with path target is admitted");
    }

    #[tokio::test]
    async fn reviews_by_target_resolves_typed_work_item_target_on_rescan_and_refresh(
    ) {
        // Story 0070: a migrated work-item-review carries `target:
        // "work-item:NNNN"`. target_path_from_entry now resolves it via
        // work_item_by_identity_key, so the path-keyed reviews_by_target
        // reverse index is populated on BOTH the full rescan (Indexer::build
        // Pass B) and the incremental refresh_one path.
        let tmp = tempfile::tempdir().unwrap();
        let work = tmp.path().join("meta/work");
        let wi_reviews = tmp.path().join("meta/reviews/work");
        std::fs::create_dir_all(&work).unwrap();
        std::fs::create_dir_all(&wi_reviews).unwrap();
        std::fs::write(
            work.join("0042-foo.md"),
            "---\nid: \"0042\"\ntitle: Foo\n---\n",
        )
        .unwrap();
        std::fs::write(
            wi_reviews.join("0042-foo-review-1.md"),
            "---\ntarget: \"work-item:0042\"\n---\n",
        )
        .unwrap();
        let mut map = HashMap::new();
        map.insert("work".into(), work.clone());
        map.insert("review_work".into(), wi_reviews.clone());
        let driver: Arc<dyn FileDriver> = Arc::new(LocalFileDriver::new(
            &crate::test_support::assembled_catalogue(),
            &map,
            vec![],
            vec![],
        ));
        let idx = Indexer::build(
            driver,
            crate::test_support::assembled_catalogue(),
            tmp.path().to_path_buf(),
            Arc::new(WorkItemConfig::default_numeric()),
        )
        .await
        .unwrap();

        let wi_path = std::fs::canonicalize(work.join("0042-foo.md")).unwrap();
        assert_eq!(
            idx.reviews_by_target(&wi_path).await.len(),
            1,
            "rescan: typed work-item target resolves the reverse edge"
        );

        // Incremental refresh of the review re-resolves the same edge.
        let rev_path =
            std::fs::canonicalize(wi_reviews.join("0042-foo-review-1.md"))
                .unwrap();
        idx.refresh_one(&rev_path, &RecordingSink::default())
            .await
            .unwrap();
        assert_eq!(
            idx.reviews_by_target(&wi_path).await.len(),
            1,
            "refresh_one: typed work-item target re-resolves the reverse edge"
        );
    }

    #[tokio::test]
    async fn target_path_from_entry_rejects_malformed_values() {
        let tmp = tempfile::tempdir().unwrap();
        let plans = tmp.path().join("meta/plans");
        let reviews = tmp.path().join("meta/reviews/plans");
        std::fs::create_dir_all(&plans).unwrap();
        std::fs::create_dir_all(&reviews).unwrap();
        std::fs::write(plans.join("a.md"), "---\ntitle: A\n---\n").unwrap();
        // Each malformed target keeps the review indexable but should
        // contribute no reverse-index key.
        let cases = [
            ("rev-empty.md", "target: \"\""),
            ("rev-escape.md", "target: \"../escape.md\""),
            ("rev-abs.md", "target: \"/etc/passwd\""),
            ("rev-back.md", "target: \"foo\\\\bar\""),
            ("rev-collapse.md", "target: \"foo/../escape.md\""),
            ("rev-num.md", "target: 42"),
            ("rev-null.md", "target: null"),
            ("rev-list.md", "target: [\"a\"]"),
        ];
        for (name, fm) in cases {
            std::fs::write(
                reviews.join(name),
                format!("---\n{fm}\n---\n# review with malformed target\n"),
            )
            .unwrap();
        }
        let mut map = HashMap::new();
        map.insert("plans".into(), plans);
        map.insert("review_plans".into(), reviews.clone());
        let driver: Arc<dyn FileDriver> = Arc::new(LocalFileDriver::new(
            &crate::test_support::assembled_catalogue(),
            &map,
            vec![],
            vec![],
        ));
        let idx = Indexer::build(
            driver,
            crate::test_support::assembled_catalogue(),
            tmp.path().to_path_buf(),
            Arc::new(WorkItemConfig::default_numeric()),
        )
        .await
        .unwrap();

        // Each review entry is admitted to the primary index.
        for (name, _) in cases {
            let p = std::fs::canonicalize(reviews.join(name)).unwrap();
            assert!(
                idx.get(&p).await.is_some(),
                "review {name} must still be indexed"
            );
        }
        // No reverse-index keys were inserted.
        let map_guard = idx.reviews_by_target.read().await;
        assert!(
            map_guard.is_empty(),
            "malformed targets must not produce reverse-index keys",
        );
    }

    #[tokio::test]
    async fn rescan_clears_the_secondary_maps_before_repopulating() {
        let tmp = tempfile::tempdir().unwrap();
        let (idx, _plan_path, _review_path) =
            build_with_plan_and_review(tmp.path()).await;
        // Inject stale data into three of the secondary maps.
        idx.documents_by_address.write().await.insert(
            LinkageAddress::new("adr", "ADR-9999"),
            PathBuf::from("/nonexistent/ADR-9999.md"),
        );
        idx.work_item_by_identity_key.write().await.insert(
            "99".to_string(),
            PathBuf::from("/nonexistent/9999-work-item.md"),
        );
        idx.reviews_by_target.write().await.insert(
            PathBuf::from("/nonexistent/plan.md"),
            BTreeSet::from([PathBuf::from("/nonexistent/review.md")]),
        );

        idx.rescan_with_diff(&RecordingSink::default())
            .await
            .unwrap();

        let address_map = idx.documents_by_address.read().await;
        let work_item_map = idx.work_item_by_identity_key.read().await;
        let reviews_map = idx.reviews_by_target.read().await;
        assert!(
            !address_map.contains_key(&LinkageAddress::new("adr", "ADR-9999")),
            "stale address cleared on rescan"
        );
        assert!(
            !work_item_map.contains_key("99"),
            "stale work item cleared on rescan"
        );
        assert!(
            !reviews_map.contains_key(&PathBuf::from("/nonexistent/plan.md")),
            "stale review-target cleared on rescan",
        );
    }

    #[tokio::test]
    async fn concurrent_rescan_and_target_migration_under_rescan_lock() {
        let tmp = tempfile::tempdir().unwrap();
        let plans = tmp.path().join("meta/plans");
        let reviews = tmp.path().join("meta/reviews/plans");
        std::fs::create_dir_all(&plans).unwrap();
        std::fs::create_dir_all(&reviews).unwrap();
        std::fs::write(plans.join("a.md"), "---\ntitle: A\n---\n").unwrap();
        std::fs::write(plans.join("b.md"), "---\ntitle: B\n---\n").unwrap();
        let review = reviews.join("rev-1.md");
        std::fs::write(&review, "---\ntarget: \"meta/plans/a.md\"\n---\n")
            .unwrap();
        let mut map = HashMap::new();
        map.insert("plans".into(), plans.clone());
        map.insert("review_plans".into(), reviews);
        let driver: Arc<dyn FileDriver> = Arc::new(LocalFileDriver::new(
            &crate::test_support::assembled_catalogue(),
            &map,
            vec![],
            vec![],
        ));
        let idx = Arc::new(
            Indexer::build(
                driver,
                crate::test_support::assembled_catalogue(),
                tmp.path().to_path_buf(),
                Arc::new(WorkItemConfig::default_numeric()),
            )
            .await
            .unwrap(),
        );

        let (reached_tx, reached_rx) = tokio::sync::oneshot::channel::<()>();
        let (proceed_tx, proceed_rx) = tokio::sync::oneshot::channel::<()>();
        idx.install_post_secondary_update_hook(PostSecondaryUpdateHook {
            reached: reached_tx,
            proceed: proceed_rx,
        })
        .await;

        // Migrate target from A to B; the writer holds the rescan_lock
        // permit while parked at the post-secondary-update barrier.
        std::fs::write(&review, "---\ntarget: \"meta/plans/b.md\"\n---\n")
            .unwrap();
        let writer_idx = idx.clone();
        let writer_review = review.clone();
        let writer = tokio::spawn(async move {
            writer_idx
                .refresh_one(&writer_review, &RecordingSink::default())
                .await
                .unwrap();
        });

        reached_rx.await.expect("writer reached barrier");

        // While the writer is parked, the rescan_lock semaphore must
        // be empty — try_acquire must fail.
        let permit = idx.rescan_lock().try_acquire_owned();
        assert!(
            permit.is_err(),
            "rescan_lock must be held by writer at the barrier",
        );

        // Schedule a rescan; it must wait for the writer to release.
        let rescan_idx = idx.clone();
        let rescan = tokio::spawn(async move {
            rescan_idx
                .rescan_with_diff(&RecordingSink::default())
                .await
                .unwrap();
        });

        // Release the writer.
        proceed_tx.send(()).expect("writer awaiting proceed");
        writer.await.unwrap();
        rescan.await.unwrap();

        let plan_a = std::fs::canonicalize(plans.join("a.md")).unwrap();
        let plan_b = std::fs::canonicalize(plans.join("b.md")).unwrap();
        let inbound_a = idx.reviews_by_target(&plan_a).await;
        let inbound_b = idx.reviews_by_target(&plan_b).await;
        assert!(inbound_a.is_empty(), "review must not be under A");
        assert_eq!(
            inbound_b.len(),
            1,
            "review must be under exactly one target (B)"
        );
    }

    async fn build_indexer_with_work_items(
        tmp: &Path,
        work_items: &[(&str, &str)],
        other_docs: &[(&str, &str)],
    ) -> Indexer {
        let work_dir = tmp.join("meta/work");
        let plan_dir = tmp.join("meta/plans");
        std::fs::create_dir_all(&work_dir).unwrap();
        std::fs::create_dir_all(&plan_dir).unwrap();

        for (filename, content) in work_items {
            std::fs::write(work_dir.join(filename), content).unwrap();
        }
        for (path, content) in other_docs {
            let full = tmp.join(path);
            std::fs::create_dir_all(full.parent().unwrap()).unwrap();
            std::fs::write(&full, content).unwrap();
        }

        let mut dir_map = HashMap::new();
        dir_map.insert("work".into(), work_dir);
        dir_map.insert("plans".into(), plan_dir);
        let driver: Arc<dyn FileDriver> = Arc::new(LocalFileDriver::new(
            &crate::test_support::assembled_catalogue(),
            &dir_map,
            vec![],
            vec![],
        ));
        let work_item_cfg = Arc::new(WorkItemConfig::default_numeric());
        Indexer::build(
            driver,
            crate::test_support::assembled_catalogue(),
            tmp.to_path_buf(),
            work_item_cfg,
        )
        .await
        .unwrap()
    }

    #[tokio::test]
    async fn reverse_cross_ref_index_populates_work_item_refs_by_id() {
        let tmp = tempfile::tempdir().unwrap();
        let idx = build_indexer_with_work_items(
            tmp.path(),
            &[("0001-epic.md", "---\ntitle: Epic\n---\n")],
            &[(
                "meta/plans/2026-05-01-plan.md",
                "---\ntitle: A Plan\nwork_item_id: \"0001\"\n---\n",
            )],
        )
        .await;
        let refs = idx.work_item_refs_by_id("0001").await;
        assert_eq!(
            refs.len(),
            1,
            "plan should appear in work-item 0001's refs"
        );
        assert!(refs[0]
            .rel_path
            .to_string_lossy()
            .contains("2026-05-01-plan.md"));
    }

    #[tokio::test]
    async fn reverse_cross_ref_excludes_self_reference() {
        let tmp = tempfile::tempdir().unwrap();
        // Work-item 0001 has parent: 0001 in its own frontmatter.
        let idx = build_indexer_with_work_items(
            tmp.path(),
            &[(
                "0001-self-ref.md",
                "---\nid: \"0001\"\ntitle: Self Ref\nparent: 0001\n---\n",
            )],
            &[],
        )
        .await;
        let refs = idx.work_item_refs_by_id("0001").await;
        assert!(
            refs.is_empty(),
            "self-referencing work-item must not appear in its own refs"
        );
    }

    #[tokio::test]
    async fn reverse_cross_ref_handles_two_way_cycle() {
        let tmp = tempfile::tempdir().unwrap();
        // A.parent=0002, B.parent=0001 — mutual cycle.
        let idx = build_indexer_with_work_items(
            tmp.path(),
            &[
                ("0001-a.md", "---\ntitle: A\nparent: 0002\n---\n"),
                ("0002-b.md", "---\ntitle: B\nparent: 0001\n---\n"),
            ],
            &[],
        )
        .await;
        let refs_a = idx.work_item_refs_by_id("0001").await;
        let refs_b = idx.work_item_refs_by_id("0002").await;
        assert_eq!(
            refs_a.len(),
            1,
            "0001 should be referenced by B exactly once"
        );
        assert_eq!(
            refs_b.len(),
            1,
            "0002 should be referenced by A exactly once"
        );
        assert!(refs_a[0].rel_path.to_string_lossy().contains("0002-b.md"));
        assert!(refs_b[0].rel_path.to_string_lossy().contains("0001-a.md"));
    }

    #[tokio::test]
    async fn reverse_cross_ref_to_unknown_id_is_silently_dropped() {
        let tmp = tempfile::tempdir().unwrap();
        // Plan references work-item 9999 which doesn't exist; no panic.
        let idx = build_indexer_with_work_items(
            tmp.path(),
            &[("0001-real.md", "---\ntitle: Real\n---\n")],
            &[(
                "meta/plans/2026-05-01-plan.md",
                "---\ntitle: Orphan Plan\nwork_item_id: \"9999\"\n---\n",
            )],
        )
        .await;
        // 0001 has no refs from any document.
        let refs = idx.work_item_refs_by_id("0001").await;
        assert!(refs.is_empty());
        // No panic; silently dropped.
    }

    #[tokio::test]
    async fn reverse_cross_ref_dedups_within_same_source_doc() {
        let tmp = tempfile::tempdir().unwrap();
        // Plan has work_item_id: 0001, parent: 0001 — two refs to same ID.
        let idx = build_indexer_with_work_items(
            tmp.path(),
            &[("0001-epic.md", "---\ntitle: Epic\n---\n")],
            &[(
                "meta/plans/2026-05-01-plan.md",
                "---\ntitle: Dup Plan\nwork_item_id: \"0001\"\nparent: 0001\n---\n",
            )],
        )
        .await;
        let refs = idx.work_item_refs_by_id("0001").await;
        // work_item_id: wins over ticket:, so work_item_refs = ["0001", "0001"]
        // after canonicalisation and dedup, only one entry is added for the plan.
        assert_eq!(refs.len(), 1, "same source doc should appear at most once");
    }

    #[tokio::test]
    async fn composition_plan_review_and_work_item_ref_both_surface() {
        // ADR-0017 precedent: a work-item can be both the review target (via
        // reviews_by_target) AND referenced by a work-item cross-ref field.
        // Both must surface together in declared_inbound.
        let tmp = tempfile::tempdir().unwrap();
        let work_dir = tmp.path().join("meta/work");
        let plan_dir = tmp.path().join("meta/plans");
        let review_dir = tmp.path().join("meta/reviews/plans");
        std::fs::create_dir_all(&work_dir).unwrap();
        std::fs::create_dir_all(&plan_dir).unwrap();
        std::fs::create_dir_all(&review_dir).unwrap();

        std::fs::write(
            work_dir.join("0001-epic.md"),
            "---\ntitle: Epic\n---\n",
        )
        .unwrap();
        // A plan that references the work item via work_item_id:
        std::fs::write(
            plan_dir.join("2026-05-01-plan.md"),
            "---\ntitle: A Plan\nwork_item_id: \"0001\"\n---\n",
        )
        .unwrap();
        // A plan-review whose `target:` points at the work item directly
        // (uses the PlanReviews doc type so reviews_by_target indexes it)
        std::fs::write(
            review_dir.join("0001-epic-review-1.md"),
            "---\ntitle: Review\ntarget: \"meta/work/0001-epic.md\"\n---\n",
        )
        .unwrap();

        let mut dir_map = HashMap::new();
        dir_map.insert("work".into(), work_dir.clone());
        dir_map.insert("plans".into(), plan_dir);
        dir_map.insert("review_plans".into(), review_dir);
        let driver: Arc<dyn FileDriver> = Arc::new(LocalFileDriver::new(
            &crate::test_support::assembled_catalogue(),
            &dir_map,
            vec![],
            vec![],
        ));
        let work_item_cfg = Arc::new(WorkItemConfig::default_numeric());
        let idx = Indexer::build(
            driver,
            crate::test_support::assembled_catalogue(),
            tmp.path().to_path_buf(),
            work_item_cfg,
        )
        .await
        .unwrap();

        let work_item_path =
            std::fs::canonicalize(work_dir.join("0001-epic.md")).unwrap();
        let via_review = idx.reviews_by_target(&work_item_path).await;
        let via_ref = idx.work_item_refs_by_id("0001").await;

        assert_eq!(
            via_review.len(),
            1,
            "review must appear under work-item path"
        );
        assert_eq!(via_ref.len(), 1, "plan must appear under work-item ID");
        assert!(
            via_review[0]
                .rel_path
                .to_string_lossy()
                .contains("0001-epic-review-1.md"),
            "review entry path must match"
        );
        assert!(
            via_ref[0]
                .rel_path
                .to_string_lossy()
                .contains("2026-05-01-plan.md"),
            "ref entry path must match"
        );
    }

    #[tokio::test]
    async fn id_uses_frontmatter_when_present() {
        let tmp = tempfile::tempdir().unwrap();
        let work_dir = tmp.path().join("meta/work");
        std::fs::create_dir_all(&work_dir).unwrap();
        std::fs::write(
            work_dir.join("ENG-0042-foo.md"),
            "---\ntitle: F\nid: \"ENG-0042\"\n---\n",
        )
        .unwrap();
        let mut map = HashMap::new();
        map.insert("work".into(), work_dir.clone());
        let driver: Arc<dyn FileDriver> = Arc::new(LocalFileDriver::new(
            &crate::test_support::assembled_catalogue(),
            &map,
            vec![],
            vec![],
        ));
        let cfg =
            Arc::new(WorkItemConfig::new(crate::config::scheme_for_test(
                "{project}-{number:04d}",
                Some("ENG"),
            )));
        let idx = Indexer::build(
            driver,
            crate::test_support::assembled_catalogue(),
            tmp.path().to_path_buf(),
            cfg,
        )
        .await
        .unwrap();
        let entry = idx
            .get(&work_dir.join("ENG-0042-foo.md"))
            .await
            .expect("indexed");
        assert_eq!(entry.work_item_id.as_deref(), Some("ENG-0042"));
    }

    fn fc_for(s: &str) -> crate::file_driver::FileContent {
        crate::file_driver::FileContent {
            bytes: s.as_bytes().to_vec(),
            etag: "etag".into(),
            mtime_ms: 0,
            size: s.len() as u64,
        }
    }

    #[test]
    fn work_item_identity_resolves_via_unified_id_key() {
        // `id:` is primary and wins over the filename (9999), routed through
        // displayed_id — no legacy `work_item_id:` present.
        let cfg = crate::config::WorkItemConfig::default_numeric();
        let entry = build_entry(
            DocTypeKey::WORK_ITEMS,
            PathBuf::from("/repo/meta/work/9999-x.md"),
            &fc_for("---\ntitle: T\nid: \"0042\"\n---\nbody\n"),
            Path::new("/repo"),
            &cfg,
            Placement::Flat,
        );
        assert_eq!(entry.work_item_id.as_deref(), Some("0042"));
    }

    #[tokio::test]
    async fn id_frontmatter_bare_digits_is_off_pattern_and_shows_no_id() {
        let tmp = tempfile::tempdir().unwrap();
        let work_dir = tmp.path().join("meta/work");
        std::fs::create_dir_all(&work_dir).unwrap();
        std::fs::write(
            work_dir.join("0001-foo.md"),
            "---\ntitle: F\nid: \"42\"\n---\n",
        )
        .unwrap();
        let mut map = HashMap::new();
        map.insert("work".into(), work_dir.clone());
        let driver: Arc<dyn FileDriver> = Arc::new(LocalFileDriver::new(
            &crate::test_support::assembled_catalogue(),
            &map,
            vec![],
            vec![],
        ));
        let cfg =
            Arc::new(WorkItemConfig::new(crate::config::scheme_for_test(
                "{project}-{number:04d}",
                Some("ENG"),
            )));
        let idx = Indexer::build(
            driver,
            crate::test_support::assembled_catalogue(),
            tmp.path().to_path_buf(),
            cfg,
        )
        .await
        .unwrap();
        let entry = idx
            .get(&work_dir.join("0001-foo.md"))
            .await
            .expect("indexed");
        assert_eq!(entry.work_item_id, None);
        assert!(idx.untrusted_corpus_problem().is_some());
    }

    #[tokio::test]
    async fn id_frontmatter_foreign_prefix_passes_through() {
        let tmp = tempfile::tempdir().unwrap();
        let work_dir = tmp.path().join("meta/work");
        std::fs::create_dir_all(&work_dir).unwrap();
        // The workspace's local ID prefix is ENG, but the file declares a
        // foreign prefix — must passthrough verbatim.
        std::fs::write(
            work_dir.join("OPS-0007-foo.md"),
            "---\ntitle: F\nid: \"OPS-0007\"\n---\n",
        )
        .unwrap();
        let mut map = HashMap::new();
        map.insert("work".into(), work_dir.clone());
        let driver: Arc<dyn FileDriver> = Arc::new(LocalFileDriver::new(
            &crate::test_support::assembled_catalogue(),
            &map,
            vec![],
            vec![],
        ));
        let cfg =
            Arc::new(WorkItemConfig::new(crate::config::scheme_for_test(
                "{project}-{number:04d}",
                Some("ENG"),
            )));
        let idx = Indexer::build(
            driver,
            crate::test_support::assembled_catalogue(),
            tmp.path().to_path_buf(),
            cfg,
        )
        .await
        .unwrap();
        let entry = idx
            .get(&work_dir.join("OPS-0007-foo.md"))
            .await
            .expect("indexed");
        assert_eq!(entry.work_item_id.as_deref(), Some("OPS-0007"));
    }

    #[tokio::test]
    async fn id_frontmatter_shape_invalid_resolves_none() {
        let tmp = tempfile::tempdir().unwrap();
        let work_dir = tmp.path().join("meta/work");
        std::fs::create_dir_all(&work_dir).unwrap();
        std::fs::write(
            work_dir.join("0001-foo.md"),
            "---\ntitle: F\nid: \"PROJ-1.2\"\n---\n",
        )
        .unwrap();
        let mut map = HashMap::new();
        map.insert("work".into(), work_dir.clone());
        let driver: Arc<dyn FileDriver> = Arc::new(LocalFileDriver::new(
            &crate::test_support::assembled_catalogue(),
            &map,
            vec![],
            vec![],
        ));
        let cfg = Arc::new(WorkItemConfig::default_numeric());
        let idx = Indexer::build(
            driver,
            crate::test_support::assembled_catalogue(),
            tmp.path().to_path_buf(),
            cfg,
        )
        .await
        .unwrap();
        let entry = idx
            .get(&work_dir.join("0001-foo.md"))
            .await
            .expect("indexed");
        assert_eq!(
            entry.work_item_id, None,
            "shape-invalid id: resolves to None (no fallback to the filename)",
        );
    }

    #[tokio::test]
    async fn work_item_id_none_when_id_absent() {
        let tmp = tempfile::tempdir().unwrap();
        let work_dir = tmp.path().join("meta/work");
        std::fs::create_dir_all(&work_dir).unwrap();
        std::fs::write(
            work_dir.join("foo-without-number.md"),
            "---\ntitle: F\n---\n",
        )
        .unwrap();
        let mut map = HashMap::new();
        map.insert("work".into(), work_dir.clone());
        let driver: Arc<dyn FileDriver> = Arc::new(LocalFileDriver::new(
            &crate::test_support::assembled_catalogue(),
            &map,
            vec![],
            vec![],
        ));
        let cfg = Arc::new(WorkItemConfig::default_numeric());
        let idx = Indexer::build(
            driver,
            crate::test_support::assembled_catalogue(),
            tmp.path().to_path_buf(),
            cfg,
        )
        .await
        .unwrap();
        let entry = idx
            .get(&work_dir.join("foo-without-number.md"))
            .await
            .expect("indexed");
        assert_eq!(entry.work_item_id, None);
    }

    #[tokio::test]
    async fn target_path_resolves_typed_linkage_plan_form() {
        let tmp = tempfile::tempdir().unwrap();
        let plans = tmp.path().join("meta/plans");
        let reviews = tmp.path().join("meta/reviews/plans");
        std::fs::create_dir_all(&plans).unwrap();
        std::fs::create_dir_all(&reviews).unwrap();
        std::fs::write(
            plans.join("2026-04-18-foo.md"),
            "---\nid: \"2026-04-18-foo\"\ntitle: Foo\n---\nbody\n",
        )
        .unwrap();
        std::fs::write(
            reviews.join("2026-04-18-foo-review-1.md"),
            "---\ntype: plan-review\ntarget: \"plan:2026-04-18-foo\"\n---\nbody\n",
        )
        .unwrap();
        let mut map = HashMap::new();
        map.insert("plans".into(), plans.clone());
        map.insert("review_plans".into(), reviews);
        let driver: Arc<dyn FileDriver> = Arc::new(LocalFileDriver::new(
            &crate::test_support::assembled_catalogue(),
            &map,
            vec![],
            vec![],
        ));
        let idx = Indexer::build(
            driver,
            crate::test_support::assembled_catalogue(),
            tmp.path().to_path_buf(),
            Arc::new(WorkItemConfig::default_numeric()),
        )
        .await
        .unwrap();

        let plan_path =
            std::fs::canonicalize(plans.join("2026-04-18-foo.md")).unwrap();
        let inbound = idx.reviews_by_target(&plan_path).await;
        assert_eq!(
            inbound.len(),
            1,
            "typed-linkage target should resolve via documents_by_address"
        );
    }

    #[tokio::test]
    async fn target_path_legacy_path_form_still_resolves() {
        let tmp = tempfile::tempdir().unwrap();
        let (idx, plan_path, _) = build_with_plan_and_review(tmp.path()).await;
        let inbound = idx.reviews_by_target(&plan_path).await;
        assert_eq!(inbound.len(), 1, "path-form target must still resolve");
    }

    #[tokio::test]
    async fn target_path_typed_linkage_unknown_id_resolves_to_none() {
        let tmp = tempfile::tempdir().unwrap();
        let plans = tmp.path().join("meta/plans");
        let reviews = tmp.path().join("meta/reviews/plans");
        std::fs::create_dir_all(&plans).unwrap();
        std::fs::create_dir_all(&reviews).unwrap();
        std::fs::write(
            reviews.join("review-1.md"),
            "---\ntype: plan-review\ntarget: \"plan:no-such-id\"\n---\nbody\n",
        )
        .unwrap();
        let mut map = HashMap::new();
        map.insert("plans".into(), plans);
        map.insert("review_plans".into(), reviews);
        let driver: Arc<dyn FileDriver> = Arc::new(LocalFileDriver::new(
            &crate::test_support::assembled_catalogue(),
            &map,
            vec![],
            vec![],
        ));
        let idx = Indexer::build(
            driver,
            crate::test_support::assembled_catalogue(),
            tmp.path().to_path_buf(),
            Arc::new(WorkItemConfig::default_numeric()),
        )
        .await
        .unwrap();

        let map_guard = idx.reviews_by_target.read().await;
        assert!(
            map_guard.is_empty(),
            "unresolved typed-linkage target must not produce a reverse-index key"
        );
    }

    #[tokio::test]
    async fn target_path_typed_linkage_empty_id_resolves_to_none() {
        let tmp = tempfile::tempdir().unwrap();
        let plans = tmp.path().join("meta/plans");
        let reviews = tmp.path().join("meta/reviews/plans");
        std::fs::create_dir_all(&plans).unwrap();
        std::fs::create_dir_all(&reviews).unwrap();
        std::fs::write(
            reviews.join("review-empty.md"),
            "---\ntype: plan-review\ntarget: \"plan:\"\n---\nbody\n",
        )
        .unwrap();
        let mut map = HashMap::new();
        map.insert("plans".into(), plans);
        map.insert("review_plans".into(), reviews);
        let driver: Arc<dyn FileDriver> = Arc::new(LocalFileDriver::new(
            &crate::test_support::assembled_catalogue(),
            &map,
            vec![],
            vec![],
        ));
        let idx = Indexer::build(
            driver,
            crate::test_support::assembled_catalogue(),
            tmp.path().to_path_buf(),
            Arc::new(WorkItemConfig::default_numeric()),
        )
        .await
        .unwrap();

        let map_guard = idx.reviews_by_target.read().await;
        assert!(
            map_guard.is_empty(),
            "empty typed-linkage id must not produce a reverse-index key"
        );
    }

    #[tokio::test]
    async fn target_path_typed_linkage_resolves_regardless_of_iteration_order()
    {
        // Validates the two-pass build approach: a plan-review whose
        // source plan happens to be enumerated after it must still
        // resolve once Pass A has populated documents_by_address.
        let tmp = tempfile::tempdir().unwrap();
        let plans = tmp.path().join("meta/plans");
        let reviews = tmp.path().join("meta/reviews/plans");
        std::fs::create_dir_all(&plans).unwrap();
        std::fs::create_dir_all(&reviews).unwrap();
        // Filenames are alphabetic; the review sorts before the plan in
        // most file-driver enumerations. Pass A folds both before Pass B
        // resolves reviews_by_target, so the order is irrelevant.
        std::fs::write(
            reviews.join("aaa-review-1.md"),
            "---\ntype: plan-review\ntarget: \"plan:zzz-target-plan\"\n---\nbody\n",
        )
        .unwrap();
        std::fs::write(
            plans.join("zzz-target-plan.md"),
            "---\nid: \"zzz-target-plan\"\ntitle: Target\n---\nbody\n",
        )
        .unwrap();
        let mut map = HashMap::new();
        map.insert("plans".into(), plans.clone());
        map.insert("review_plans".into(), reviews);
        let driver: Arc<dyn FileDriver> = Arc::new(LocalFileDriver::new(
            &crate::test_support::assembled_catalogue(),
            &map,
            vec![],
            vec![],
        ));
        let idx = Indexer::build(
            driver,
            crate::test_support::assembled_catalogue(),
            tmp.path().to_path_buf(),
            Arc::new(WorkItemConfig::default_numeric()),
        )
        .await
        .unwrap();

        let plan_path =
            std::fs::canonicalize(plans.join("zzz-target-plan.md")).unwrap();
        let inbound = idx.reviews_by_target(&plan_path).await;
        assert_eq!(
            inbound.len(),
            1,
            "two-pass build must resolve typed linkage regardless of enumeration order"
        );
    }

    #[tokio::test]
    async fn a_plan_s_address_follows_it_through_refresh_one() {
        let tmp = tempfile::tempdir().unwrap();
        let plans = tmp.path().join("meta/plans");
        let reviews = tmp.path().join("meta/reviews/plans");
        std::fs::create_dir_all(&plans).unwrap();
        std::fs::create_dir_all(&reviews).unwrap();
        let plan = plans.join("2026-04-18-foo.md");
        std::fs::write(
            &plan,
            "---\nid: \"2026-04-18-foo\"\ntitle: Foo\n---\nbody\n",
        )
        .unwrap();
        let mut map = HashMap::new();
        map.insert("plans".into(), plans.clone());
        map.insert("review_plans".into(), reviews);
        let driver: Arc<dyn FileDriver> = Arc::new(LocalFileDriver::new(
            &crate::test_support::assembled_catalogue(),
            &map,
            vec![],
            vec![],
        ));
        let idx = Indexer::build(
            driver,
            crate::test_support::assembled_catalogue(),
            tmp.path().to_path_buf(),
            Arc::new(WorkItemConfig::default_numeric()),
        )
        .await
        .unwrap();

        // After initial build, documents_by_address contains the plan.
        {
            let m = idx.documents_by_address.read().await;
            assert!(
                m.contains_key(&plan_at("2026-04-18-foo")),
                "plan should be indexed"
            );
        }

        // Mutate the plan's id and refresh.
        std::fs::write(
            &plan,
            "---\nid: \"2026-04-18-foo-renamed\"\ntitle: Foo\n---\nbody\n",
        )
        .unwrap();
        idx.refresh_one(&plan, &RecordingSink::default())
            .await
            .unwrap();
        {
            let m = idx.documents_by_address.read().await;
            assert!(
                !m.contains_key(&plan_at("2026-04-18-foo")),
                "old id should be removed after refresh"
            );
            assert!(
                m.contains_key(&plan_at("2026-04-18-foo-renamed")),
                "new id should be inserted after refresh"
            );
        }

        // Delete the plan and confirm documents_by_address no longer
        // contains it.
        std::fs::remove_file(&plan).unwrap();
        idx.refresh_one(&plan, &RecordingSink::default())
            .await
            .unwrap();
        {
            let m = idx.documents_by_address.read().await;
            assert!(
                !m.contains_key(&plan_at("2026-04-18-foo-renamed")),
                "deleted plan should be removed from documents_by_address"
            );
        }
    }
}

#[cfg(test)]
mod target_path_resolution_tests {
    use super::*;
    use crate::test_support::entry_for_test;

    fn addresses_with_plan(
        id: &str,
        path: PathBuf,
    ) -> HashMap<LinkageAddress, PathBuf> {
        HashMap::from([(LinkageAddress::new("plan", id), path)])
    }

    #[test]
    fn work_item_review_with_path_target_resolves_to_work_item_path() {
        let mut entry =
            entry_for_test(DocTypeKey::WORK_ITEM_REVIEWS, "x", 0, "R");
        entry.frontmatter = serde_json::json!({
            "target": "meta/work/0033-design-token-system.md"
        });
        let root = PathBuf::from("/repo");
        let resolved = target_path_from_entry(
            &entry,
            &addresses_with_plan(
                "ignored",
                PathBuf::from("/repo/meta/plans/x.md"),
            ),
            &HashMap::new(),
            &crate::config::WorkItemConfig::default(),
            &root,
        );
        assert_eq!(
            resolved,
            Some(PathBuf::from("/repo/meta/work/0033-design-token-system.md"))
        );
    }

    #[test]
    fn validation_with_path_target_resolves_to_plan_path() {
        let mut entry = entry_for_test(DocTypeKey::VALIDATIONS, "x", 0, "V");
        entry.frontmatter = serde_json::json!({
            "target": "meta/plans/2026-04-21-foo.md"
        });
        let root = PathBuf::from("/repo");
        let resolved = target_path_from_entry(
            &entry,
            &HashMap::new(),
            &HashMap::new(),
            &crate::config::WorkItemConfig::default(),
            &root,
        );
        assert_eq!(
            resolved,
            Some(PathBuf::from("/repo/meta/plans/2026-04-21-foo.md"))
        );
    }

    #[test]
    fn plan_review_with_typed_plan_id_resolves_via_its_address() {
        let mut entry = entry_for_test(DocTypeKey::PLAN_REVIEWS, "x", 0, "R");
        entry.frontmatter = serde_json::json!({
            "target": "plan:2026-05-31-0040-pipeline"
        });
        let plans = addresses_with_plan(
            "2026-05-31-0040-pipeline",
            PathBuf::from("/repo/meta/plans/2026-05-31-0040-pipeline.md"),
        );
        let resolved = target_path_from_entry(
            &entry,
            &plans,
            &HashMap::new(),
            &crate::config::WorkItemConfig::default(),
            &PathBuf::from("/repo"),
        );
        assert_eq!(
            resolved,
            Some(PathBuf::from(
                "/repo/meta/plans/2026-05-31-0040-pipeline.md"
            ))
        );
    }

    #[test]
    fn pr_review_with_path_target_resolves_to_target_path() {
        let mut entry = entry_for_test(DocTypeKey::PR_REVIEWS, "x", 0, "PRR");
        entry.frontmatter = serde_json::json!({
            "target": "meta/prs/42-foo.md"
        });
        let resolved = target_path_from_entry(
            &entry,
            &HashMap::new(),
            &HashMap::new(),
            &crate::config::WorkItemConfig::default(),
            &PathBuf::from("/repo"),
        );
        assert_eq!(resolved, Some(PathBuf::from("/repo/meta/prs/42-foo.md")));
    }

    #[test]
    fn entry_without_target_field_resolves_to_none() {
        let entry = entry_for_test(DocTypeKey::PLAN_REVIEWS, "x", 0, "R");
        let resolved = target_path_from_entry(
            &entry,
            &HashMap::new(),
            &HashMap::new(),
            &crate::config::WorkItemConfig::default(),
            &PathBuf::from("/repo"),
        );
        assert_eq!(resolved, None);
    }

    #[test]
    fn non_target_carrying_doc_types_return_none() {
        for kind in [
            DocTypeKey::PLANS,
            DocTypeKey::RESEARCH,
            DocTypeKey::WORK_ITEMS,
        ] {
            let mut entry = entry_for_test(kind, "x", 0, "T");
            entry.frontmatter =
                serde_json::json!({ "target": "meta/plans/foo.md" });
            assert_eq!(
                target_path_from_entry(
                    &entry,
                    &HashMap::new(),
                    &HashMap::new(),
                    &crate::config::WorkItemConfig::default(),
                    &PathBuf::from("/repo")
                ),
                None,
                "{kind:?} should not resolve target:",
            );
        }
    }

    #[test]
    fn typed_work_item_target_resolves_via_work_item_by_identity_key() {
        // Story 0070 types work-item-review targets to `work-item:NNNN`;
        // target_path_from_entry now resolves them through
        // work_item_by_identity_key (canonicalising the raw id first), so the
        // path-keyed
        // reviews_by_target reverse index stays populated. (Was previously
        // pinned to return None and resolved only by the cluster-key resolver.)
        let mut entry =
            entry_for_test(DocTypeKey::WORK_ITEM_REVIEWS, "x", 0, "R");
        entry.frontmatter = serde_json::json!({ "target": "work-item:0042" });
        let mut work_item_by_identity_key = HashMap::new();
        work_item_by_identity_key.insert(
            "0042".to_string(),
            PathBuf::from("/repo/meta/work/0042-foo.md"),
        );
        let resolved = target_path_from_entry(
            &entry,
            &HashMap::new(),
            &work_item_by_identity_key,
            &crate::config::WorkItemConfig::default(),
            &PathBuf::from("/repo"),
        );
        assert_eq!(
            resolved,
            Some(PathBuf::from("/repo/meta/work/0042-foo.md"))
        );
    }

    #[test]
    fn typed_adr_and_pr_targets_return_none() {
        for raw in ["adr:0034", "pr:42"] {
            let mut entry =
                entry_for_test(DocTypeKey::PR_REVIEWS, "x", 0, "PRR");
            entry.frontmatter = serde_json::json!({ "target": raw });
            assert_eq!(
                target_path_from_entry(
                    &entry,
                    &HashMap::new(),
                    &HashMap::new(),
                    &crate::config::WorkItemConfig::default(),
                    &PathBuf::from("/repo")
                ),
                None,
                "raw={raw}",
            );
        }
    }

    #[test]
    fn path_target_with_traversal_is_rejected_by_normalize_target_key() {
        let mut entry = entry_for_test(DocTypeKey::PLAN_REVIEWS, "x", 0, "R");
        entry.frontmatter = serde_json::json!({ "target": "../../etc/passwd" });
        assert_eq!(
            target_path_from_entry(
                &entry,
                &HashMap::new(),
                &HashMap::new(),
                &crate::config::WorkItemConfig::default(),
                &PathBuf::from("/repo")
            ),
            None,
        );
    }

    #[test]
    fn path_target_resolves_against_supplied_project_root() {
        let mut entry = entry_for_test(DocTypeKey::PLAN_REVIEWS, "x", 0, "R");
        entry.frontmatter =
            serde_json::json!({ "target": "meta/plans/foo.md" });
        let resolved = target_path_from_entry(
            &entry,
            &HashMap::new(),
            &HashMap::new(),
            &crate::config::WorkItemConfig::default(),
            &PathBuf::from("/repo/alt"),
        );
        assert_eq!(
            resolved,
            Some(PathBuf::from("/repo/alt/meta/plans/foo.md"))
        );
    }
}

#[cfg(test)]
mod set_enumeration_tests {
    use super::*;
    use crate::config::WorkItemConfig;
    use crate::file_driver::LocalFileDriver;
    use crate::test_support::RecordingSink;

    const TOPICS: &str = "meta/research/topics";
    const INVENTORIES: &str = "meta/research/design-inventories";
    const PLANS: &str = "meta/plans";
    const ROOT: &str = "---\nid: \"the-set\"\ntitle: The set\n---\n";
    const DOC: &str = "---\ntitle: A member\n---\nbody\n";

    pub(super) fn write(root: &Path, files: &[(&str, &str)]) {
        for (file, content) in files {
            let path = root.join(file);
            std::fs::create_dir_all(path.parent().unwrap()).unwrap();
            std::fs::write(path, content).unwrap();
        }
    }

    pub(super) fn set_mtime_ms(path: &Path, ms: u64) {
        std::fs::File::options()
            .write(true)
            .open(path)
            .unwrap()
            .set_modified(
                std::time::UNIX_EPOCH + std::time::Duration::from_millis(ms),
            )
            .unwrap();
    }

    pub(super) async fn index_of(root: &Path) -> Indexer {
        let catalogue = crate::test_support::assembled_catalogue();
        let paths = HashMap::from([
            ("research_topics".to_string(), root.join(TOPICS)),
            (
                "research_design_inventories".to_string(),
                root.join(INVENTORIES),
            ),
            ("plans".to_string(), root.join(PLANS)),
        ]);
        let driver: Arc<dyn FileDriver> =
            Arc::new(LocalFileDriver::new(&catalogue, &paths, vec![], vec![]));
        Indexer::build(
            driver,
            catalogue,
            root.to_path_buf(),
            Arc::new(WorkItemConfig::default_numeric()),
        )
        .await
        .unwrap()
    }

    async fn layout(
        files: &[(&str, &str)],
    ) -> (tempfile::TempDir, PathBuf, Indexer) {
        let tmp = tempfile::tempdir().unwrap();
        let root = tmp.path().canonicalize().unwrap();
        write(&root, files);
        let indexer = index_of(&root).await;
        (tmp, root, indexer)
    }

    async fn member_paths(indexer: &Indexer, directory: &Path) -> Vec<String> {
        indexer
            .set_members(directory)
            .await
            .iter()
            .filter_map(|member| member.set_placement())
            .map(|placement| placement.set_relative_path.clone())
            .collect()
    }

    async fn asset_paths(indexer: &Indexer, directory: &Path) -> Vec<String> {
        indexer
            .set_assets(directory)
            .await
            .into_iter()
            .map(|asset| asset.placement.set_relative_path)
            .collect()
    }

    async fn indexed_paths(indexer: &Indexer, root: &Path) -> Vec<String> {
        let mut paths: Vec<String> = indexer
            .documents_including_members()
            .await
            .iter()
            .map(|entry| {
                entry
                    .path
                    .strip_prefix(root)
                    .unwrap()
                    .to_string_lossy()
                    .into_owned()
            })
            .collect();
        paths.sort();
        paths
    }

    fn serialised(entry: Option<IndexEntry>) -> serde_json::Value {
        serde_json::to_value(entry.expect("an indexed entry")).unwrap()
    }

    #[tokio::test]
    async fn each_set_is_indexed_with_exactly_its_shapes_members() {
        let (_tmp, root, indexer) = layout(&[
            ("meta/research/topics/s/manifest.md", ROOT),
            ("meta/research/topics/s/brief.md", DOC),
            ("meta/research/topics/s/outline.md", DOC),
            ("meta/research/topics/s/synthesis.md", DOC),
            ("meta/research/topics/s/findings/01-a.md", DOC),
            ("meta/research/topics/s/findings/01-a.levels/1.md", DOC),
            ("meta/research/topics/s/reports/r.md", DOC),
            ("meta/research/topics/s/notes.txt", DOC),
            ("meta/research/topics/s/findings/sub/x.md", DOC),
            ("meta/research/design-inventories/i/inventory.md", ROOT),
            (
                "meta/research/design-inventories/i/screenshots/a.png",
                "png",
            ),
            (
                "meta/research/design-inventories/i/prototype-full/x.html",
                "x",
            ),
            ("meta/research/design-inventories/i/assets/y.svg", "svg"),
            ("meta/research/design-inventories/i/notes.txt", "notes"),
        ])
        .await;
        let topic = root.join(TOPICS).join("s");
        let inventory = root.join(INVENTORIES).join("i");

        assert_eq!(
            member_paths(&indexer, &topic).await,
            vec![
                "brief.md",
                "findings/01-a.levels/1.md",
                "findings/01-a.md",
                "outline.md",
                "reports/r.md",
                "synthesis.md",
            ]
        );
        assert!(asset_paths(&indexer, &topic).await.is_empty());
        assert!(member_paths(&indexer, &inventory).await.is_empty());
        assert_eq!(
            asset_paths(&indexer, &inventory).await,
            vec!["screenshots/a.png"]
        );
        assert_eq!(indexer.documents_including_members().await.len(), 8);
    }

    #[tokio::test]
    async fn a_set_is_read_whole_by_its_type_and_id() {
        let (_tmp, _root, indexer) = layout(&[
            ("meta/research/topics/s/manifest.md", ROOT),
            ("meta/research/topics/s/brief.md", DOC),
            ("meta/research/design-inventories/i/inventory.md", ROOT),
            ("meta/research/design-inventories/i/screenshots/a.png", "a"),
        ])
        .await;
        let relative_paths = |set: &IndexedSet| {
            let members = set.members.iter().filter_map(|member| {
                Some(member.set_placement()?.set_relative_path.clone())
            });
            let assets = set
                .assets
                .iter()
                .map(|asset| asset.placement.set_relative_path.clone());
            members.chain(assets).collect::<Vec<_>>()
        };

        let topic = indexer
            .indexed_set(DocTypeKey::TOPIC_RESEARCH, "the-set")
            .await
            .unwrap();
        let inventory = indexer
            .indexed_set(DocTypeKey::DESIGN_INVENTORIES, "the-set")
            .await
            .unwrap();

        assert_eq!(
            topic.root.rel_path,
            Path::new("meta/research/topics/s/manifest.md")
        );
        assert_eq!(relative_paths(&topic), ["brief.md"]);
        assert_eq!(
            inventory.root.rel_path,
            Path::new("meta/research/design-inventories/i/inventory.md")
        );
        assert_eq!(relative_paths(&inventory), ["screenshots/a.png"]);
        assert!(indexer
            .indexed_set(DocTypeKey::TOPIC_RESEARCH, "no-such-set")
            .await
            .is_none());
    }

    #[tokio::test]
    async fn a_set_of_ten_members_lists_as_one_entry() {
        let mut files: Vec<(String, &str)> =
            vec![("meta/research/topics/s/manifest.md".into(), ROOT)];
        files.extend((1..=10).map(|n| {
            (format!("meta/research/topics/s/findings/{n:02}-f.md"), DOC)
        }));
        let files: Vec<(&str, &str)> = files
            .iter()
            .map(|(file, content)| (file.as_str(), *content))
            .collect();
        let (_tmp, root, indexer) = layout(&files).await;

        assert_eq!(
            indexer.all_by_type(DocTypeKey::TOPIC_RESEARCH).await.len(),
            1
        );
        assert_eq!(
            indexer
                .set_members(&root.join(TOPICS).join("s"))
                .await
                .len(),
            10
        );
    }

    #[cfg(unix)]
    #[tokio::test]
    async fn a_set_whose_root_escapes_the_doc_roots_is_left_out_alone() {
        let tmp = tempfile::tempdir().unwrap();
        let root = tmp.path().canonicalize().unwrap();
        write(
            &root,
            &[
                ("outside/manifest.md", ROOT),
                ("meta/research/topics/escaping/brief.md", DOC),
                ("meta/research/topics/kept/manifest.md", ROOT),
                ("meta/research/topics/kept/brief.md", DOC),
            ],
        );
        std::os::unix::fs::symlink(
            root.join("outside/manifest.md"),
            root.join(TOPICS).join("escaping/manifest.md"),
        )
        .unwrap();

        let indexer = index_of(&root).await;

        assert_eq!(
            indexed_paths(&indexer, &root).await,
            vec![
                "meta/research/topics/kept/brief.md",
                "meta/research/topics/kept/manifest.md",
            ]
        );
    }

    #[tokio::test]
    async fn a_member_too_large_to_read_is_left_out_of_its_set_alone() {
        let (_tmp, root, _) = layout(&[
            ("meta/research/topics/s/manifest.md", ROOT),
            ("meta/research/topics/s/brief.md", DOC),
        ])
        .await;
        let oversized =
            std::fs::File::create(root.join(TOPICS).join("s/outline.md"))
                .unwrap();
        oversized.set_len(10 * 1024 * 1024 + 1).unwrap();

        let indexer = index_of(&root).await;

        assert_eq!(
            member_paths(&indexer, &root.join(TOPICS).join("s")).await,
            vec!["brief.md"]
        );
    }

    #[tokio::test]
    async fn members_are_indexed_at_their_set_relative_paths() {
        let (_tmp, root, indexer) = layout(&[
            ("meta/research/topics/s/manifest.md", ROOT),
            ("meta/research/topics/s/brief.md", DOC),
            ("meta/research/topics/s/findings/01-a.md", DOC),
            ("meta/research/topics/s/findings/01-a.levels/2-1.md", DOC),
            ("meta/research/topics/s/reports/r.md", DOC),
        ])
        .await;

        assert_eq!(
            member_paths(&indexer, &root.join(TOPICS).join("s")).await,
            vec![
                "brief.md",
                "findings/01-a.levels/2-1.md",
                "findings/01-a.md",
                "reports/r.md",
            ]
        );
    }

    #[tokio::test]
    async fn a_malformed_root_still_has_its_members_indexed() {
        let (_tmp, root, indexer) = layout(&[
            (
                "meta/research/topics/s/manifest.md",
                "---\ntitle: \"unclosed\n---\n",
            ),
            ("meta/research/topics/s/brief.md", DOC),
        ])
        .await;
        let directory = root.join(TOPICS).join("s");

        let set_root = indexer.get(&directory.join("manifest.md")).await;
        assert_eq!(set_root.unwrap().frontmatter_state, "malformed");
        let members = indexer.set_members(&directory).await;
        assert_eq!(members.len(), 1);
        assert_eq!(members[0].set_placement().unwrap().context.set_id, "s");
    }

    #[tokio::test]
    async fn a_directory_without_its_root_indexes_nothing() {
        let (_tmp, root, indexer) = layout(&[
            ("meta/research/topics/s/brief.md", DOC),
            ("meta/research/topics/s/findings/01-a.md", DOC),
            (
                "meta/research/design-inventories/i/screenshots/a.png",
                "png",
            ),
        ])
        .await;

        assert!(indexer.documents_including_members().await.is_empty());
        assert!(asset_paths(&indexer, &root.join(INVENTORIES).join("i"))
            .await
            .is_empty());
    }

    #[tokio::test]
    async fn members_carry_their_own_frontmatter_marks() {
        let (_tmp, root, indexer) = layout(&[
            ("meta/research/topics/s/manifest.md", ROOT),
            ("meta/research/topics/s/brief.md", DOC),
            (
                "meta/research/topics/s/findings/01-a.md",
                "---\ntitle: \"unclosed\n---\n",
            ),
            ("meta/research/topics/s/findings/02-b.md", "# B\n"),
        ])
        .await;

        let marks: Vec<(String, String)> = indexer
            .set_members(&root.join(TOPICS).join("s"))
            .await
            .into_iter()
            .map(|member| {
                (
                    member.set_placement().unwrap().set_relative_path.clone(),
                    member.frontmatter_state,
                )
            })
            .collect();
        assert_eq!(
            marks,
            vec![
                ("brief.md".into(), "parsed".into()),
                ("findings/01-a.md".into(), "malformed".into()),
                ("findings/02-b.md".into(), "absent".into()),
            ]
        );
    }

    #[tokio::test]
    async fn every_record_of_a_set_carries_the_sets_id() {
        let (_tmp, root, indexer) = layout(&[
            ("meta/research/topics/s/manifest.md", ROOT),
            ("meta/research/topics/s/brief.md", DOC),
            (
                "meta/research/topics/s/findings/01-cost-model.md",
                "plain\n",
            ),
        ])
        .await;
        let directory = root.join(TOPICS).join("s");

        for member in indexer.set_members(&directory).await {
            let context = &member.set_placement().unwrap().context;
            assert_eq!(context.set_id, "the-set");
            assert_eq!(context.set_slug.as_deref(), Some("s"));
            assert_eq!(context.set_directory, directory);
            assert_eq!(member.slug, None);
        }
        let finding = indexer
            .get(&directory.join("findings/01-cost-model.md"))
            .await
            .unwrap();
        assert_eq!(
            finding.title,
            frontmatter::title_from(
                &FrontmatterState::Absent,
                "",
                "01-cost-model"
            )
        );
    }

    #[tokio::test]
    async fn an_asset_record_carries_its_place_size_and_mtime() {
        let mut files =
            vec![("meta/research/design-inventories/i/inventory.md", ROOT)];
        let screenshots = [
            "meta/research/design-inventories/i/screenshots/a.png",
            "meta/research/design-inventories/i/screenshots/b.png",
            "meta/research/design-inventories/i/screenshots/c.png",
            "meta/research/design-inventories/i/screenshots/d.png",
            "meta/research/design-inventories/i/screenshots/e.png",
        ];
        files.extend(screenshots.iter().map(|file| (*file, "png")));
        files.push((
            "meta/research/design-inventories/i/screenshots/Some File (v2).png",
            "seven b",
        ));
        let tmp = tempfile::tempdir().unwrap();
        let root = tmp.path().canonicalize().unwrap();
        write(&root, &files);
        let directory = root.join(INVENTORIES).join("i");
        let spaced = directory.join("screenshots/Some File (v2).png");
        set_mtime_ms(&spaced, 1_700_000_000_000);
        let indexer = index_of(&root).await;

        let assets = indexer.set_assets(&directory).await;

        assert_eq!(assets.len(), 6);
        let asset = &assets[0];
        assert_eq!(
            asset.placement.set_relative_path,
            "screenshots/Some File (v2).png"
        );
        assert_eq!(asset.doc_type, DocTypeKey::DESIGN_INVENTORIES);
        assert_eq!(asset.path, spaced);
        assert_eq!(
            asset.rel_path,
            PathBuf::from(INVENTORIES).join("i/screenshots/Some File (v2).png")
        );
        assert_eq!(asset.placement.context.set_id, "the-set");
        assert_eq!(asset.size, 7);
        assert_eq!(asset.mtime_ms, 1_700_000_000_000);
    }

    #[tokio::test]
    async fn dot_prefixed_paths_in_a_set_doc_root_are_not_indexed() {
        let (_tmp, root, indexer) = layout(&[
            ("meta/research/topics/s/manifest.md", ROOT),
            ("meta/research/topics/s/findings/01-a.md", DOC),
            ("meta/research/topics/s/findings/.01-x-web.md.invalid", DOC),
            ("meta/research/topics/s/.conduct-run.json", "{}"),
            ("meta/research/topics/s/.scratch/x.md", DOC),
            ("meta/research/topics/s/findings/.tmp-AbC123", DOC),
            ("meta/research/topics/.draft.tmp/manifest.md", ROOT),
            ("meta/research/topics/.draft.tmp/brief.md", DOC),
        ])
        .await;

        assert_eq!(
            indexed_paths(&indexer, &root).await,
            vec![
                "meta/research/topics/s/findings/01-a.md",
                "meta/research/topics/s/manifest.md",
            ]
        );
    }

    #[tokio::test]
    async fn a_dot_prefixed_document_of_a_flat_type_is_indexed() {
        let (_tmp, root, indexer) = layout(&[
            ("meta/plans/.hidden.md", "---\ntitle: Hidden\n---\n"),
            ("meta/plans/2026-01-01-a.md", DOC),
        ])
        .await;

        assert_eq!(
            indexed_paths(&indexer, &root).await,
            vec!["meta/plans/.hidden.md", "meta/plans/2026-01-01-a.md"]
        );
    }

    #[tokio::test]
    async fn an_inventory_lists_as_its_inventory_document() {
        let (_tmp, _root, indexer) = layout(&[
            (
                "meta/research/design-inventories/i/inventory.md",
                "---\ntitle: Inv\nstatus: accepted\n\
                 date: \"2026-05-06\"\n---\n",
            ),
            (
                "meta/research/design-inventories/i/screenshots/a.png",
                "png",
            ),
        ])
        .await;

        let listing = indexer.all_by_type(DocTypeKey::DESIGN_INVENTORIES).await;
        assert_eq!(listing.len(), 1);
        assert_eq!(listing[0].title, "Inv");
        assert_eq!(listing[0].frontmatter["status"], "accepted");
        assert_eq!(listing[0].frontmatter["date"], "2026-05-06");
    }

    #[tokio::test]
    async fn a_sets_latest_change_follows_its_assets() {
        let tmp = tempfile::tempdir().unwrap();
        let root = tmp.path().canonicalize().unwrap();
        write(
            &root,
            &[
                ("meta/research/design-inventories/i/inventory.md", ROOT),
                (
                    "meta/research/design-inventories/i/screenshots/a.png",
                    "png",
                ),
            ],
        );
        let directory = root.join(INVENTORIES).join("i");
        set_mtime_ms(&directory.join("inventory.md"), 1_000);
        set_mtime_ms(&directory.join("screenshots/a.png"), 9_000);
        let indexer = index_of(&root).await;

        let aggregates = indexer.library_aggregates(&Selection::new()).await;

        let latest = aggregates.per_type[&DocTypeKey::DESIGN_INVENTORIES]
            .latest
            .clone()
            .unwrap();
        assert_eq!(latest.modified_at, 9_000);
    }

    #[tokio::test]
    async fn refreshing_a_member_indexes_it_as_a_full_rescan_does() {
        let (_tmp, root, indexer) = layout(&[
            ("meta/research/topics/s/manifest.md", ROOT),
            ("meta/research/topics/s/brief.md", DOC),
        ])
        .await;
        let finding = root.join(TOPICS).join("s/findings/01-a.md");
        write(&root, &[("meta/research/topics/s/findings/01-a.md", DOC)]);
        let counts = indexer.counts_by_type().await;

        indexer
            .refresh_one(&finding, &RecordingSink::default())
            .await
            .unwrap();

        assert_eq!(
            serialised(indexer.get(&finding).await),
            serialised(index_of(&root).await.get(&finding).await)
        );
        assert_eq!(
            indexer.all_by_type(DocTypeKey::TOPIC_RESEARCH).await.len(),
            1
        );
        assert_eq!(indexer.counts_by_type().await, counts);
    }

    #[tokio::test]
    async fn refreshing_a_file_the_shape_does_not_hold_leaves_it_unindexed() {
        let (_tmp, root, indexer) = layout(&[
            ("meta/research/topics/s/manifest.md", ROOT),
            ("meta/research/topics/s/brief.md", DOC),
        ])
        .await;
        write(
            &root,
            &[
                ("meta/research/topics/s/notes.md", DOC),
                ("meta/research/topics/s/.scratch.md", DOC),
            ],
        );

        for file in ["notes.md", ".scratch.md"] {
            let path = root.join(TOPICS).join("s").join(file);
            indexer
                .refresh_one(&path, &RecordingSink::default())
                .await
                .unwrap();
            assert!(indexer.get(&path).await.is_none(), "{file}");
        }
        assert_eq!(
            indexed_paths(&indexer, &root).await,
            vec![
                "meta/research/topics/s/brief.md",
                "meta/research/topics/s/manifest.md",
            ]
        );
    }

    #[tokio::test]
    async fn refreshing_a_deleted_member_removes_only_that_member() {
        let (_tmp, root, indexer) = layout(&[
            ("meta/research/topics/s/manifest.md", ROOT),
            ("meta/research/topics/s/brief.md", DOC),
            ("meta/research/topics/s/findings/01-a.md", DOC),
        ])
        .await;
        let finding = root.join(TOPICS).join("s/findings/01-a.md");
        std::fs::remove_file(&finding).unwrap();

        indexer
            .refresh_one(&finding, &RecordingSink::default())
            .await
            .unwrap();

        assert_eq!(
            indexed_paths(&indexer, &root).await,
            vec![
                "meta/research/topics/s/brief.md",
                "meta/research/topics/s/manifest.md",
            ]
        );
    }

    #[tokio::test]
    async fn refreshing_a_root_whose_id_changed_moves_every_members_set_id() {
        let (_tmp, root, indexer) = layout(&[
            ("meta/research/topics/s/manifest.md", ROOT),
            ("meta/research/topics/s/brief.md", DOC),
            ("meta/research/topics/s/findings/01-a.md", DOC),
        ])
        .await;
        let directory = root.join(TOPICS).join("s");
        let manifest = directory.join("manifest.md");
        std::fs::write(&manifest, "---\nid: \"renamed\"\n---\n").unwrap();

        indexer
            .refresh_one(&manifest, &RecordingSink::default())
            .await
            .unwrap();

        let set_ids: Vec<String> = indexer
            .set_members(&directory)
            .await
            .iter()
            .map(|m| m.set_placement().unwrap().context.set_id.clone())
            .collect();
        assert_eq!(set_ids, vec!["renamed", "renamed"]);
    }

    #[tokio::test]
    async fn refreshing_a_member_edited_on_disk_keeps_it_in_its_set() {
        let (_tmp, root, indexer) = layout(&[
            ("meta/research/topics/s/manifest.md", ROOT),
            ("meta/research/topics/s/brief.md", DOC),
        ])
        .await;
        let brief = root.join(TOPICS).join("s/brief.md");
        std::fs::write(&brief, "---\ntitle: Brief\nstatus: done\n---\n")
            .unwrap();

        indexer
            .refresh_one(&brief, &RecordingSink::default())
            .await
            .unwrap();

        assert_eq!(
            indexer.all_by_type(DocTypeKey::TOPIC_RESEARCH).await.len(),
            1
        );
        let member = indexer.get(&brief).await.unwrap();
        assert!(member.is_member());
        assert_eq!(member.set_placement().unwrap().context.set_id, "the-set");
        assert_eq!(member.frontmatter["status"], "done");
    }
}

#[cfg(test)]
mod set_membership_tests {
    use super::*;
    use crate::test_support::RecordingSink;
    use crate::test_support::{
        dossier, dossiers, entry_for_test, set_member_for_test,
        set_root_for_test,
    };

    async fn indexed(records: Vec<IndexEntry>) -> Indexer {
        Indexer::from_records(PathBuf::from("/x"), records).await
    }

    fn paths_of(entries: &[IndexEntry]) -> Vec<PathBuf> {
        let mut paths: Vec<PathBuf> =
            entries.iter().map(|e| e.path.clone()).collect();
        paths.sort();
        paths
    }

    #[tokio::test]
    async fn the_listing_accessors_hold_the_root_and_no_member() {
        let root = dossier("dossier-a");
        let member = set_member_for_test(&root, "notes/a.md");
        let indexer = indexed(vec![root.clone(), member]).await;

        assert_eq!(
            paths_of(&indexer.documents_excluding_members().await),
            vec![root.path.clone()]
        );
        assert_eq!(
            paths_of(&indexer.all_by_type(dossiers()).await),
            vec![root.path.clone()]
        );
        assert_eq!(indexer.counts_by_type().await.get(&dossiers()), Some(&1));
    }

    #[tokio::test]
    async fn the_explicit_accessors_reach_members() {
        let root = dossier("dossier-a");
        let report = set_member_for_test(&root, "reports/r.md");
        let brief = set_member_for_test(&root, "brief.md");
        let finding = set_member_for_test(&root, "findings/01-a.md");
        let other = dossier("dossier-b");
        let stranger = set_member_for_test(&other, "brief.md");
        let indexer = indexed(vec![
            root.clone(),
            report.clone(),
            brief.clone(),
            finding.clone(),
            other.clone(),
            stranger.clone(),
        ])
        .await;

        let members: Vec<PathBuf> = indexer
            .set_members(Path::new("/x/dossier-a"))
            .await
            .into_iter()
            .map(|e| e.path)
            .collect();
        assert_eq!(
            members,
            vec![
                brief.path.clone(),
                finding.path.clone(),
                report.path.clone()
            ]
        );
        assert_eq!(
            paths_of(&indexer.documents_including_members().await),
            paths_of(&[root, report, brief, finding.clone(), other, stranger])
        );
        assert_eq!(
            indexer.get(&finding.path).await.map(|e| e.path),
            Some(finding.path)
        );
    }

    #[tokio::test]
    async fn library_aggregates_count_and_facet_the_root_alone() {
        let mut root = dossier("dossier-a");
        root.frontmatter = serde_json::json!({ "status": "draft" });
        let mut member = set_member_for_test(&root, "notes/a.md");
        member.frontmatter = serde_json::json!({ "status": "final" });
        member.slug = Some("another-slug".into());
        let indexer = indexed(vec![root, member]).await;

        let aggregates = indexer.library_aggregates(&Selection::new()).await;
        let per = &aggregates.per_type[&dossiers()];
        assert_eq!(per.count, 1);
        assert_eq!(
            per.facet_options["status"],
            BTreeMap::from([("draft".to_string(), 1)])
        );
        assert_eq!(
            per.facet_options["clusterSlug"],
            BTreeMap::from([("dossier-a".to_string(), 1)])
        );
    }

    #[tokio::test]
    async fn a_sets_latest_change_is_its_newest_document() {
        let mut root = dossier("dossier-a");
        root.mtime_ms = 10;
        let mut member = set_member_for_test(&root, "notes/a.md");
        member.mtime_ms = 50;
        let mut other = dossier("dossier-b");
        other.mtime_ms = 30;
        let indexer = indexed(vec![root.clone(), member, other]).await;

        let aggregates = indexer.library_aggregates(&Selection::new()).await;
        let latest = aggregates.per_type[&dossiers()].latest.clone().unwrap();
        assert_eq!(latest.rel_path, root.served_rel_path());
        assert_eq!(latest.modified_at, 50);
    }

    fn set_mtime_ms(path: &Path, ms: u64) {
        std::fs::File::options()
            .write(true)
            .open(path)
            .unwrap()
            .set_modified(
                std::time::SystemTime::UNIX_EPOCH
                    + std::time::Duration::from_millis(ms),
            )
            .unwrap();
    }

    #[tokio::test]
    async fn refreshing_a_set_root_moves_its_sets_latest_change() {
        let tmp = tempfile::tempdir().unwrap();
        let root = tmp.path().canonicalize().unwrap();
        let topics = root.join("meta/research/topics");
        let manifest = topics.join("caching/manifest.md");
        std::fs::create_dir_all(manifest.parent().unwrap()).unwrap();
        std::fs::write(&manifest, "---\nid: \"caching\"\n---\n").unwrap();
        set_mtime_ms(&manifest, 1_000);
        let catalogue = crate::test_support::assembled_catalogue();
        let driver: Arc<dyn FileDriver> =
            Arc::new(crate::file_driver::LocalFileDriver::new(
                &catalogue,
                &HashMap::from([("research_topics".to_string(), topics)]),
                vec![],
                vec![],
            ));
        let indexer = Indexer::build(
            driver,
            catalogue,
            root,
            Arc::new(crate::config::WorkItemConfig::default_numeric()),
        )
        .await
        .unwrap();

        set_mtime_ms(&manifest, 9_000);
        indexer
            .refresh_one(&manifest, &RecordingSink::default())
            .await
            .unwrap();

        let aggregates = indexer.library_aggregates(&Selection::new()).await;
        let latest = aggregates.per_type[&DocTypeKey::TOPIC_RESEARCH]
            .latest
            .clone()
            .unwrap();
        assert_eq!(latest.modified_at, 9_000);
    }

    #[tokio::test]
    async fn a_member_sharing_its_roots_id_leaves_the_root_its_id() {
        let root = set_root_for_test(dossiers(), "dir-a", "cover.md", "set-x");
        let member = set_member_for_test(&root, "notes/a.md");
        let indexer = indexed(vec![root.clone(), member.clone()]).await;

        let id_of = |entry: Option<IndexEntry>| entry.map(|e| e.document_id);
        assert_eq!(
            id_of(indexer.get(&root.path).await).as_deref(),
            Some("set-x")
        );
        assert_eq!(
            id_of(indexer.get(&member.path).await).as_deref(),
            Some("set-x")
        );
    }

    #[tokio::test]
    async fn documents_by_address_holds_no_member() {
        let root = dossier("dossier-a");
        let sharing = set_member_for_test(&root, "notes/a.md");
        let mut own = set_member_for_test(&root, "notes/b.md");
        own.frontmatter_id = Some("member-only".into());
        let indexer = indexed(vec![root.clone(), sharing, own]).await;

        let at = |id: &str| LinkageAddress::new("dossier", id);
        assert_eq!(
            indexer.document_at(&at("dossier-a")).await.map(|e| e.path),
            Some(root.path)
        );
        assert!(indexer.document_at(&at("member-only")).await.is_none());
    }

    #[tokio::test]
    async fn work_item_by_identity_key_holds_no_member() {
        let root = dossier("dossier-a");
        let mut sharing = set_member_for_test(&root, "notes/a.md");
        sharing.identity_key = Some("0007".into());
        let mut alone = set_member_for_test(&root, "notes/b.md");
        alone.identity_key = Some("0008".into());
        let mut item = entry_for_test(DocTypeKey::WORK_ITEMS, "w", 0, "W");
        item.path = PathBuf::from("/x/work/0007-w.md");
        item.identity_key = Some("0007".into());
        let indexer = indexed(vec![root, sharing, alone, item.clone()]).await;

        let holders = indexer.work_item_by_identity_key_snapshot().await;
        assert_eq!(holders.get("0007"), Some(&item.path));
        assert_eq!(holders.get("0008"), None);
    }

    #[tokio::test]
    async fn reviews_by_target_holds_no_member() {
        let mut root = dossier("dossier-a");
        root.frontmatter = serde_json::json!({ "target": "meta/plans/p.md" });
        let member = set_member_for_test(&root, "notes/a.md");
        let indexer = indexed(vec![root.clone(), member]).await;

        let reviews = indexer
            .reviews_by_target(Path::new("/x/meta/plans/p.md"))
            .await;
        assert_eq!(paths_of(&reviews), vec![root.path]);
    }

    #[tokio::test]
    async fn work_item_refs_by_target_holds_members() {
        let root = dossier("dossier-a");
        let mut member = set_member_for_test(&root, "notes/a.md");
        member.work_item_refs = vec!["0042".into()];
        let indexer = indexed(vec![root, member.clone()]).await;

        assert_eq!(
            paths_of(&indexer.work_item_refs_by_id("0042").await),
            vec![member.path]
        );
    }

    #[test]
    fn a_members_link_keys_are_its_sets() {
        let root = set_root_for_test(dossiers(), "dossier-a", "cover.md", "s");
        let mut member = set_member_for_test(&root, "notes/a.md");
        member.slug = None;
        member.document_id = "own".into();

        let keys = link_keys_of(&member);

        assert_eq!(
            (keys.slug.as_deref(), keys.document_id.as_str()),
            (Some("dossier-a"), "s")
        );
    }

    #[test]
    fn a_roots_link_keys_are_its_own() {
        let mut root = dossier("dossier-a");
        root.slug = Some("root-slug".into());
        root.document_id = "root-id".into();

        let keys = link_keys_of(&root);

        assert_eq!(
            (keys.slug.as_deref(), keys.document_id.as_str()),
            (Some("root-slug"), "root-id")
        );
    }

    #[test]
    fn a_documents_link_keys_outside_a_set_are_its_own() {
        let mut plan = entry_for_test(DocTypeKey::PLANS, "foo", 0, "Foo");
        plan.document_id = "plan-id".into();

        let keys = link_keys_of(&plan);

        assert_eq!(
            (keys.slug.as_deref(), keys.document_id.as_str()),
            (Some("foo"), "plan-id")
        );
    }

    #[test]
    fn a_members_search_key_is_its_stem_and_anything_elses_its_slug() {
        let root = dossier("dossier-a");
        let member = set_member_for_test(&root, "findings/01-cost.md");

        assert_eq!(member.search_key(), Some("01-cost"));
        assert_eq!(root.search_key(), Some("dossier-a"));
    }
}

#[cfg(test)]
mod change_tests {
    use super::set_enumeration_tests::{index_of, set_mtime_ms, write};
    use super::*;
    use crate::test_support::RecordingSink;

    const TOPICS: &str = "meta/research/topics";
    const INVENTORIES: &str = "meta/research/design-inventories";
    const ROOT: &str = "---\nid: \"the-set\"\ntitle: The set\n---\n";
    const DOC: &str = "---\ntitle: A member\n---\nbody\n";

    struct Layout {
        _tmp: tempfile::TempDir,
        root: PathBuf,
        indexer: Indexer,
    }

    async fn layout(files: &[(&str, &str)], mtime_ms: u64) -> Layout {
        let tmp = tempfile::tempdir().unwrap();
        let root = tmp.path().canonicalize().unwrap();
        write(&root, files);
        for (file, _) in files {
            set_mtime_ms(&root.join(file), mtime_ms);
        }
        let indexer = index_of(&root).await;
        Layout {
            _tmp: tmp,
            root,
            indexer,
        }
    }

    impl Layout {
        async fn latest_change(&self, kind: DocTypeKey) -> i64 {
            self.indexer
                .library_aggregates(&Selection::new())
                .await
                .per_type[&kind]
                .latest
                .clone()
                .expect("a listed entry")
                .modified_at
        }

        async fn rescan(&self) -> RecordingSink {
            let sink = RecordingSink::default();
            self.indexer.rescan_with_diff(&sink).await.unwrap();
            sink
        }

        async fn rescan_observed(&self) -> (i64, i64) {
            let before = chrono::Utc::now().timestamp_millis();
            self.rescan().await;
            (before, chrono::Utc::now().timestamp_millis())
        }
    }

    fn changed_paths(
        sink: &RecordingSink,
    ) -> Vec<(Option<String>, Option<String>)> {
        let name = |path: &Path| path.to_string_lossy().into_owned();
        sink.diffs()
            .iter()
            .flat_map(|diff| {
                diff.documents
                    .iter()
                    .map(|change| {
                        (
                            change.before.as_ref().map(|e| name(&e.rel_path)),
                            change.after.as_ref().map(|e| name(&e.rel_path)),
                        )
                    })
                    .chain(diff.assets.iter().map(|change| {
                        (
                            change.before.as_ref().map(|a| name(&a.rel_path)),
                            change.after.as_ref().map(|a| name(&a.rel_path)),
                        )
                    }))
            })
            .collect()
    }

    fn path(rel_path: &str) -> Option<String> {
        rel_path.to_owned().into()
    }

    #[tokio::test]
    async fn a_rescan_hands_the_sink_each_change_it_applied() {
        let set = layout(
            &[
                ("meta/research/topics/s/manifest.md", ROOT),
                ("meta/research/topics/s/brief.md", DOC),
                ("meta/research/topics/s/outline.md", DOC),
            ],
            1_000,
        )
        .await;
        write(
            &set.root,
            &[
                ("meta/research/topics/s/brief.md", "---\ntitle: New\n---\n"),
                ("meta/research/topics/s/findings/01-a.md", DOC),
            ],
        );
        std::fs::remove_file(set.root.join(TOPICS).join("s/outline.md"))
            .unwrap();

        let sink = set.rescan().await;

        let mut changes = changed_paths(&sink);
        changes.sort();
        assert_eq!(
            changes,
            [
                (None, path("meta/research/topics/s/findings/01-a.md")),
                (
                    path("meta/research/topics/s/brief.md"),
                    path("meta/research/topics/s/brief.md")
                ),
                (path("meta/research/topics/s/outline.md"), None),
            ]
        );
    }

    #[tokio::test]
    async fn a_rescan_hands_the_sink_each_asset_change() {
        let set = layout(
            &[
                ("meta/research/design-inventories/i/inventory.md", ROOT),
                ("meta/research/design-inventories/i/screenshots/a.png", "a"),
                ("meta/research/design-inventories/i/screenshots/b.png", "b"),
            ],
            1_000,
        )
        .await;
        write(
            &set.root,
            &[
                ("meta/research/design-inventories/i/screenshots/a.png", "a2"),
                ("meta/research/design-inventories/i/screenshots/c.png", "c"),
            ],
        );
        std::fs::remove_file(
            set.root.join(INVENTORIES).join("i/screenshots/b.png"),
        )
        .unwrap();

        let sink = set.rescan().await;

        let shot =
            |name: &str| path(&format!("{INVENTORIES}/i/screenshots/{name}"));
        let mut changes = changed_paths(&sink);
        changes.sort();
        assert_eq!(
            changes,
            [
                (None, shot("c.png")),
                (shot("a.png"), shot("a.png")),
                (shot("b.png"), None),
            ]
        );
    }

    #[tokio::test]
    async fn an_asset_retimed_at_the_same_size_is_a_change() {
        let set = layout(
            &[
                ("meta/research/design-inventories/i/inventory.md", ROOT),
                ("meta/research/design-inventories/i/screenshots/a.png", "a"),
            ],
            1_000,
        )
        .await;
        let shot = format!("{INVENTORIES}/i/screenshots/a.png");
        write(&set.root, &[(shot.as_str(), "b")]);
        set_mtime_ms(&set.root.join(&shot), 9_000);

        let sink = set.rescan().await;

        assert_eq!(changed_paths(&sink), [(path(&shot), path(&shot))]);
    }

    #[tokio::test]
    async fn a_rescan_that_changes_nothing_hands_the_sink_an_empty_diff() {
        let set = layout(
            &[
                ("meta/research/design-inventories/i/inventory.md", ROOT),
                ("meta/research/design-inventories/i/screenshots/a.png", "a"),
            ],
            1_000,
        )
        .await;

        let sink = set.rescan().await;

        assert_eq!(sink.diffs().len(), 1);
        assert!(sink.diffs()[0].is_empty());
    }

    #[tokio::test]
    async fn rescans_released_together_hand_on_each_change_once() {
        let set = layout(
            &[
                ("meta/research/topics/s/manifest.md", ROOT),
                ("meta/research/topics/s/brief.md", DOC),
            ],
            1_000,
        )
        .await;
        write(
            &set.root,
            &[("meta/research/topics/s/brief.md", "---\ntitle: New\n---\n")],
        );
        let sink = RecordingSink::default();

        let (first, second) = tokio::join!(
            set.indexer.rescan_with_diff(&sink),
            set.indexer.rescan_with_diff(&sink),
        );
        first.unwrap();
        second.unwrap();

        assert_eq!(changed_paths(&sink).len(), 1);
    }

    #[tokio::test]
    async fn a_removed_member_dates_its_set_to_when_it_was_seen_gone() {
        let set = layout(
            &[
                ("meta/research/topics/s/manifest.md", ROOT),
                ("meta/research/topics/s/brief.md", DOC),
                ("meta/research/topics/s/outline.md", DOC),
            ],
            1_000,
        )
        .await;
        std::fs::remove_file(set.root.join(TOPICS).join("s/outline.md"))
            .unwrap();

        let (before, after) = set.rescan_observed().await;

        let latest = set.latest_change(DocTypeKey::TOPIC_RESEARCH).await;
        assert!(
            (before..=after).contains(&latest),
            "{latest} not within [{before}, {after}]"
        );
    }

    #[tokio::test]
    async fn a_removed_asset_dates_its_set_to_when_it_was_seen_gone() {
        let set = layout(
            &[
                ("meta/research/design-inventories/i/inventory.md", ROOT),
                ("meta/research/design-inventories/i/screenshots/a.png", "a"),
                ("meta/research/design-inventories/i/screenshots/b.png", "b"),
            ],
            1_000,
        )
        .await;
        std::fs::remove_file(
            set.root.join(INVENTORIES).join("i/screenshots/b.png"),
        )
        .unwrap();

        let (before, after) = set.rescan_observed().await;

        let latest = set.latest_change(DocTypeKey::DESIGN_INVENTORIES).await;
        assert!(
            (before..=after).contains(&latest),
            "{latest} not within [{before}, {after}]"
        );
    }

    #[tokio::test]
    async fn a_changed_screenshot_moves_its_sets_latest_change() {
        let set = layout(
            &[
                ("meta/research/design-inventories/i/inventory.md", ROOT),
                ("meta/research/design-inventories/i/screenshots/a.png", "a"),
            ],
            1_000,
        )
        .await;
        let shot = set.root.join(INVENTORIES).join("i/screenshots/a.png");
        std::fs::write(&shot, "a2").unwrap();
        set_mtime_ms(&shot, 9_000);

        set.rescan().await;

        assert_eq!(
            set.latest_change(DocTypeKey::DESIGN_INVENTORIES).await,
            9_000
        );
    }

    #[tokio::test]
    async fn a_recreated_set_forgets_a_removal_from_before_it_was_deleted() {
        let files = [
            ("meta/research/topics/s/manifest.md", ROOT),
            ("meta/research/topics/s/brief.md", DOC),
            ("meta/research/topics/s/outline.md", DOC),
        ];
        let set = layout(&files, 1_000).await;
        let directory = set.root.join(TOPICS).join("s");
        std::fs::remove_file(directory.join("outline.md")).unwrap();
        set.rescan().await;
        std::fs::remove_dir_all(&directory).unwrap();
        set.rescan().await;
        write(&set.root, &files[..2]);
        for (file, _) in &files[..2] {
            set_mtime_ms(&set.root.join(file), 1_000);
        }

        set.rescan().await;

        assert_eq!(set.latest_change(DocTypeKey::TOPIC_RESEARCH).await, 1_000);
    }

    #[tokio::test]
    async fn a_case_only_rename_is_one_change_and_no_removal() {
        let set = layout(
            &[
                ("meta/research/design-inventories/i/inventory.md", ROOT),
                ("meta/research/design-inventories/i/screenshots/a.png", "a"),
            ],
            1_000,
        )
        .await;
        let screenshots = set.root.join(INVENTORIES).join("i/screenshots");
        set_mtime_ms(&screenshots.join("a.png"), 5_000);
        set.rescan().await;
        std::fs::rename(screenshots.join("a.png"), screenshots.join("a.PNG"))
            .unwrap();

        let sink = set.rescan().await;

        assert_eq!(
            changed_paths(&sink),
            [(
                path(&format!("{INVENTORIES}/i/screenshots/a.png")),
                path(&format!("{INVENTORIES}/i/screenshots/a.PNG")),
            )]
        );
        assert_eq!(
            set.latest_change(DocTypeKey::DESIGN_INVENTORIES).await,
            5_000
        );
    }

    #[tokio::test]
    async fn a_set_directory_renamed_only_in_case_is_one_change_a_document() {
        let set = layout(
            &[
                ("meta/research/topics/s/manifest.md", ROOT),
                ("meta/research/topics/s/brief.md", DOC),
            ],
            1_000,
        )
        .await;
        let topics = set.root.join(TOPICS);
        std::fs::rename(topics.join("s"), topics.join("S")).unwrap();

        let sink = set.rescan().await;

        let topic = |file: &str| path(&format!("{TOPICS}/{file}"));
        assert_eq!(
            changed_paths(&sink),
            [
                (topic("s/brief.md"), topic("S/brief.md")),
                (topic("s/manifest.md"), topic("S/manifest.md")),
            ]
        );
    }

    #[cfg(unix)]
    #[tokio::test]
    async fn a_set_doc_root_that_stops_being_a_symlink_still_refreshes_cleanly()
    {
        let tmp = tempfile::tempdir().unwrap();
        let root = tmp.path().canonicalize().unwrap();
        let topics = root.join(TOPICS);
        std::fs::create_dir_all(root.join("elsewhere")).unwrap();
        std::fs::create_dir_all(topics.parent().unwrap()).unwrap();
        std::os::unix::fs::symlink(root.join("elsewhere"), &topics).unwrap();
        let indexer = index_of(&root).await;
        std::fs::remove_file(&topics).unwrap();
        write(
            &root,
            &[
                ("meta/research/topics/s/manifest.md", ROOT),
                ("meta/research/topics/s/brief.md", DOC),
            ],
        );

        indexer
            .refresh_one(&topics.join("s/brief.md"), &RecordingSink::default())
            .await
            .unwrap();

        assert!(indexer
            .all_by_type(DocTypeKey::TOPIC_RESEARCH)
            .await
            .is_empty());
        assert!(indexer.set_members(&topics.join("s")).await.is_empty());
        assert_eq!(indexer.documents_including_members().await.len(), 0);
    }

    #[tokio::test]
    async fn refreshing_a_set_path_hands_the_sink_its_change() {
        let set = layout(
            &[
                ("meta/research/topics/s/manifest.md", ROOT),
                ("meta/research/topics/s/brief.md", DOC),
            ],
            1_000,
        )
        .await;
        let brief = set.root.join(TOPICS).join("s/brief.md");
        std::fs::write(&brief, "---\ntitle: New\n---\n").unwrap();
        let sink = RecordingSink::default();

        set.indexer.refresh_one(&brief, &sink).await.unwrap();

        assert_eq!(
            changed_paths(&sink),
            [(
                path("meta/research/topics/s/brief.md"),
                path("meta/research/topics/s/brief.md")
            )]
        );
    }
}
