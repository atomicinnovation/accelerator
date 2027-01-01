//! `accelerator work list`: scan, filter, classify and render work items.
//!
//! Read-only. The sync-status column reuses the sync engine's classifier
//! (`work::sync::plan` over `fetch::gather`) so the five rendered states are
//! a presentation mapping over one source of truth, never a second one.

use corpus_adapters::CommonMarkBody;
use corpus_adapters::FileCorpusStore;
use corpus_adapters::RealFs;
use std::collections::BTreeMap;
use std::path::Path;
use std::path::PathBuf;

use ::config::ConfigAccess;
use tracker::ExternalId;
use tracker::RemoteTracker;
use work::draft_id::DraftId;
use work::filter::canonical_reference;
use work::filter::strip_reference_prefix;
use work::filter::Filter;
use work::filter::WorkItemView;
use work::hierarchy::children_of;
use work::hierarchy::cyclic_members;
use work::hierarchy::HierarchyNode;
use work::id_scheme::IdScheme;
use work::identity::ItemIdentity;
use work::show::read_field_raw;
use work::sync::label;
use work::sync::plan;
use work::sync::RenderableState;
use work::sync::SyncDirection;
use work::sync::SyncState;
use work::work_item_files::identity_of;
use work::work_item_files::WorkItemFiles;
use work_adapters::filesystem::FilesystemWorkItemFiles;

use work_adapters::corpus_trust::refuse_untrusted_under;
use work_adapters::frontmatter_strings::FrontmatterStrings;
use work_adapters::sync::baseline;
use work_adapters::sync::baseline::Baseline;
use work_adapters::sync::baseline::Entry;
use work_adapters::sync::baseline_digester::BaselineDigester;
use work_adapters::sync::baseline_store::BaselineStore;
use work_adapters::sync::digest::split_frontmatter_and_body;
use work_adapters::sync::fetch;
use work_adapters::sync::fetch::LocalItem;
use work_adapters::sync::fetch::RetrievalStrategy;
use work_adapters::sync::fetch::WorkingCopyStatus;
use work_adapters::sync::item_snapshot::ItemSnapshot;

use crate::report_records::single_line;
use crate::sync_record_warnings::record_warning;

/// One scanned, well-formed work item with the fields the listing renders
/// plus the identifiers the classifier keys on.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ScannedItem {
    pub id: String,
    pub title: Option<String>,
    pub kind: Option<String>,
    pub status: Option<String>,
    pub priority: Option<String>,
    pub tags: Vec<String>,
    pub parent: Option<String>,
    pub path: PathBuf,
    pub external_id: Option<ExternalId>,
}

/// The scan result: every well-formed work item, plus one warning line per
/// malformed file skipped along the way.
pub struct Scan {
    pub items: Vec<ScannedItem>,
    pub warnings: Vec<String>,
}

enum Frontmatter {
    Found(String),
    Missing,
    Unclosed,
}

fn frontmatter_of(content: &str) -> Frontmatter {
    match split_frontmatter_and_body(content) {
        Ok((frontmatter, _)) => Frontmatter::Found(frontmatter),
        Err(_) if content.lines().next().is_some_and(is_fence) => {
            Frontmatter::Unclosed
        }
        Err(_) => Frontmatter::Missing,
    }
}

fn is_fence(line: &str) -> bool {
    line.starts_with("---") && line[3..].chars().all(char::is_whitespace)
}

/// `content`'s title as written, or as it reads raw when the frontmatter is
/// not valid YAML, so `work list` still shows a malformed item's title.
fn title_of(content: &str, frontmatter: &str) -> Option<String> {
    FrontmatterStrings::parse(content).map_or_else(
        |_| read_field_raw(frontmatter, "title"),
        |parsed| parsed.get("title").map(str::to_owned),
    )
}

fn scanned_item(
    identity: ItemIdentity,
    frontmatter: &str,
    content: &str,
) -> ScannedItem {
    let tags = read_field_raw(frontmatter, "tags")
        .map(|raw| work::tags::parse_current_tags(&raw))
        .unwrap_or_default();
    ScannedItem {
        id: identity.id,
        title: title_of(content, frontmatter),
        kind: read_field_raw(frontmatter, "kind"),
        status: read_field_raw(frontmatter, "status"),
        priority: read_field_raw(frontmatter, "priority"),
        tags,
        parent: read_field_raw(frontmatter, "parent")
            .filter(|raw| !raw.trim().is_empty()),
        external_id: identity.external_id.map(ExternalId::new),
        path: identity.path,
    }
}

/// Scans `work_dir` and its drafts directory for `*.md` work items.
///
/// A file with no opening fence or an unclosed one yields a skip warning; a
/// well-formed file with no `id`/`work_item_id` is silently excluded (it is
/// simply not a work item). Items are sorted by id.
///
/// # Errors
///
/// A [`kernel::Error`] when the work directory cannot be listed.
pub fn scan(work_dir: &Path) -> Result<Scan, kernel::Error> {
    let mut items = Vec::new();
    let mut warnings = Vec::new();
    for file in FilesystemWorkItemFiles::new(work_dir).files()? {
        let name = file
            .path
            .file_name()
            .map_or_else(String::new, |n| n.to_string_lossy().into_owned());
        match frontmatter_of(&file.content) {
            Frontmatter::Missing => {
                warnings.push(format!("{name}: skipped — no frontmatter"));
            }
            Frontmatter::Unclosed => {
                warnings
                    .push(format!("{name}: skipped — unclosed frontmatter"));
            }
            Frontmatter::Found(frontmatter) => {
                if let Some(identity) = identity_of(&file) {
                    items.push(scanned_item(
                        identity,
                        &frontmatter,
                        &file.content,
                    ));
                }
            }
        }
    }
    items.sort_by(|a, b| a.id.cmp(&b.id));
    Ok(Scan { items, warnings })
}

fn item_view(item: &ScannedItem) -> WorkItemView<'_> {
    WorkItemView {
        title: item.title.as_deref(),
        kind: item.kind.as_deref(),
        status: item.status.as_deref(),
        priority: item.priority.as_deref(),
        tags: &item.tags,
        parent: item.parent.as_deref(),
    }
}

/// Keeps the items satisfying every populated filter conjunct.
#[must_use]
pub fn apply_filter<'a>(
    items: &'a [ScannedItem],
    filter: &Filter,
    scheme: &IdScheme,
) -> Vec<&'a ScannedItem> {
    items
        .iter()
        .filter(|item| filter.matches(&item_view(item), scheme))
        .collect()
}

/// Classifies every item's sync state through the sync engine, keyed by id.
///
/// An item whose classification fails is left out of the map; the caller
/// then falls back to the presence-only label for it alone.
#[must_use]
pub fn classify(
    items: &[LocalItem],
    tracker: &dyn RemoteTracker,
    baseline: &Baseline,
    status: &dyn WorkingCopyStatus,
) -> BTreeMap<String, SyncState> {
    let digester = BaselineDigester::new(tracker, &CommonMarkBody);
    let facts = fetch::gather(
        items,
        baseline,
        tracker,
        status,
        RetrievalStrategy::Bulk,
        &digester,
    );
    let snapshots: Vec<ItemSnapshot<'_>> = items
        .iter()
        .map(|item| {
            let remote_content = facts
                .per_id
                .get(&item.id)
                .and_then(|(remote, _)| remote.body.clone());
            ItemSnapshot::new(&item.path, remote_content, &digester)
        })
        .collect();
    let inputs = facts.plan_inputs(items, &snapshots, baseline);
    plan::plan(
        &inputs,
        SyncDirection::Bidirectional,
        &work::sync::PlanOrders::resolving(&BTreeMap::new()),
    )
    .actions
    .into_iter()
    .map(|action| (action.id().to_owned(), action.state()))
    .collect()
}

/// The rendered `<glyph> <text>` label for one item, mapping a classified
/// state to its glyph and falling back to the presence-only label when the
/// state carries none (`remote-absent`/`indeterminate`) or was never
/// classified.
#[must_use]
pub fn sync_label(
    state: Option<SyncState>,
    external_id: Option<&ExternalId>,
) -> &'static str {
    state
        .and_then(|state| RenderableState::try_from(state).ok())
        .map_or_else(|| presence_label(external_id), label)
}

const fn presence_label(external_id: Option<&ExternalId>) -> &'static str {
    if external_id.is_some() {
        label(RenderableState::Synced)
    } else {
        label(RenderableState::Unsynced)
    }
}

const ABSENT: &str = "—";

fn cell(value: Option<&str>) -> &str {
    value.filter(|raw| !raw.is_empty()).unwrap_or(ABSENT)
}

/// Renders the filtered items as a markdown table. A column that is `—` for
/// every row is suppressed (except ID). The Sync column appears only when a
/// label map is supplied.
#[must_use]
pub fn render_table(
    items: &[&ScannedItem],
    labels: Option<&BTreeMap<String, String>>,
) -> String {
    let show_title = items.iter().any(|item| item.title.is_some());
    let show_kind = items.iter().any(|item| item.kind.is_some());
    let show_status = items.iter().any(|item| item.status.is_some());
    let show_priority = items.iter().any(|item| item.priority.is_some());

    let mut header = vec!["ID"];
    if show_title {
        header.push("Title");
    }
    if show_kind {
        header.push("Kind");
    }
    if show_status {
        header.push("Status");
    }
    if show_priority {
        header.push("Priority");
    }
    if labels.is_some() {
        header.push("Sync");
    }

    let mut lines = Vec::with_capacity(items.len() + 2);
    lines.push(format!("| {} |", header.join(" | ")));
    lines.push(format!(
        "|{}|",
        header.iter().map(|_| " --- ").collect::<Vec<_>>().join("|")
    ));
    for item in items {
        let mut row = vec![item.id.clone()];
        if show_title {
            row.push(cell(item.title.as_deref()).to_owned());
        }
        if show_kind {
            row.push(cell(item.kind.as_deref()).to_owned());
        }
        if show_status {
            row.push(cell(item.status.as_deref()).to_owned());
        }
        if show_priority {
            row.push(cell(item.priority.as_deref()).to_owned());
        }
        if let Some(labels) = labels {
            row.push(
                labels
                    .get(&item.id)
                    .map_or(ABSENT, String::as_str)
                    .to_owned(),
            );
        }
        lines.push(format!("| {} |", row.join(" | ")));
    }
    lines.join("\n")
}

fn tree_line(item: &ScannedItem, label: Option<&String>) -> String {
    let kind = cell(item.kind.as_deref());
    let status = cell(item.status.as_deref());
    let title = cell(item.title.as_deref());
    let base =
        format!("{} — {title} (kind: {kind}, status: {status})", item.id);
    match label {
        Some(label) => format!("{base} {label}"),
        None => base,
    }
}

/// Renders the parent/child tree. Items whose parent is outside the result
/// set surface at the top level (with a `(parent … not found)` suffix); a
/// parent cycle renders its members flat with a `(cycle)` marker so the walk
/// always terminates.
#[must_use]
pub fn render_hierarchy(
    items: &[&ScannedItem],
    labels: Option<&BTreeMap<String, String>>,
    scheme: &IdScheme,
) -> String {
    let canonical_id: BTreeMap<String, &ScannedItem> = items
        .iter()
        .map(|item| (canonical_reference(&item.id, scheme), *item))
        .collect();
    let parent_of = |item: &ScannedItem| -> Option<String> {
        item.parent
            .as_deref()
            .map(|raw| canonical_reference(raw, scheme))
            .filter(|key| canonical_id.contains_key(key))
    };

    let keys: Vec<String> = items
        .iter()
        .map(|item| canonical_reference(&item.id, scheme))
        .collect();
    let parents: Vec<Option<String>> =
        items.iter().map(|item| parent_of(item)).collect();
    let nodes: Vec<HierarchyNode<'_>> = keys
        .iter()
        .zip(&parents)
        .map(|(key, parent)| HierarchyNode {
            key,
            parent: parent.as_deref(),
        })
        .collect();
    let in_cycle = cyclic_members(&nodes);
    let children: BTreeMap<String, Vec<&ScannedItem>> = children_of(&nodes)
        .into_iter()
        .map(|(parent, positions)| {
            (
                parent.to_owned(),
                positions
                    .into_iter()
                    .map(|position| items[position])
                    .collect(),
            )
        })
        .collect();

    let mut lines = Vec::new();
    for ((item, key), parent) in items.iter().zip(&keys).zip(&parents) {
        let line = tree_line(item, labels.and_then(|map| map.get(&item.id)));
        if in_cycle.contains(key.as_str()) {
            lines.push(format!("{line} (cycle)"));
        } else if parent.is_some() {
            continue;
        } else if let Some(raw) = &item.parent {
            lines.push(format!(
                "{line} (parent {} not found)",
                strip_reference_prefix(raw)
            ));
        } else {
            lines.push(line);
        }
        render_children(key, &children, labels, &mut lines, 1, scheme);
    }
    lines.join("\n")
}

fn render_children(
    parent: &str,
    children: &BTreeMap<String, Vec<&ScannedItem>>,
    labels: Option<&BTreeMap<String, String>>,
    lines: &mut Vec<String>,
    depth: usize,
    scheme: &IdScheme,
) {
    let Some(group) = children.get(parent) else {
        return;
    };
    let indent = "  ".repeat(depth);
    for (position, child) in group.iter().enumerate() {
        let connector = if position + 1 == group.len() {
            "└── "
        } else {
            "├── "
        };
        lines.push(format!(
            "{indent}{connector}{}",
            tree_line(child, labels.and_then(|map| map.get(&child.id)))
        ));
        let key = canonical_reference(&child.id, scheme);
        render_children(&key, children, labels, lines, depth + 1, scheme);
    }
}

fn conjuncts(filter: &Filter) -> Vec<String> {
    let mut parts = Vec::new();
    if let Some(status) = &filter.status {
        parts.push(format!("status={status}"));
    }
    if let Some(kind) = &filter.kind {
        parts.push(format!("kind={kind}"));
    }
    if let Some(priority) = &filter.priority {
        parts.push(format!("priority={priority}"));
    }
    for tag in &filter.tags {
        parts.push(format!("tag={tag}"));
    }
    if let Some(term) = &filter.term {
        parts.push(format!("title~{term}"));
    }
    parts
}

/// The one-line filter echo printed above the results.
#[must_use]
pub fn filter_echo(filter: &Filter, count: usize) -> String {
    if filter.is_empty() {
        return format!("All work items ({count} total)");
    }
    if let Some(parent) = &filter.parent {
        if conjuncts(filter).is_empty() {
            return format!(
                "Children of {parent} ({count} matches)",
                parent = strip_reference_prefix(parent)
            );
        }
    }
    let mut parts = conjuncts(filter);
    if let Some(parent) = &filter.parent {
        parts.insert(0, format!("parent={}", strip_reference_prefix(parent)));
    }
    format!("Filter: {} ({count} matches)", parts.join(", "))
}

/// The empty-result message, with the free-text tip appended when the only
/// filter was a title search.
#[must_use]
pub fn empty_message(filter: &Filter) -> String {
    let description = if filter.is_empty() {
        "all work items".to_owned()
    } else if let Some(parent) = &filter.parent {
        if conjuncts(filter).is_empty() {
            format!("children of {}", strip_reference_prefix(parent))
        } else {
            conjuncts(filter).join(", ")
        }
    } else {
        conjuncts(filter).join(", ")
    };
    let mut message = format!("No work items matched: {description}.");
    if filter.is_title_only() {
        message.push_str(
            "\nTip: to filter by field value, use `status <value>`, \
             `kind <value>`, or `tagged <value>`.",
        );
    }
    message
}

/// The directory-not-found guidance.
#[must_use]
pub fn missing_directory_message(work_dir: &Path) -> String {
    format!(
        "Work items directory `{}` not found. Check the `paths.work` \
         configuration or run `/create-work-item` to create the first work \
         item.",
        work_dir.display()
    )
}

/// The no-items-at-all message.
#[must_use]
pub fn empty_directory_message(work_dir: &Path) -> String {
    format!("No work items found in `{}`.", work_dir.display())
}

fn local_items(items: &[ScannedItem]) -> Vec<LocalItem> {
    items
        .iter()
        .map(|item| LocalItem {
            id: item.id.clone(),
            path: item.path.clone(),
            external_id: item.external_id.clone(),
        })
        .collect()
}

/// Builds the id → label map for the Sync column.
///
/// A draft reads `draft` whatever its state. With no baseline on disk, every
/// other item is presence-only (no remote read), matching the skill's floor.
/// With a baseline, the classifier upgrades tracked items to the five-state
/// vocabulary; `remote-absent`/`indeterminate` degrade back to presence-only.
/// An item in `rewrites` carries a push the tracker still holds rewritten,
/// accepted or not.
#[must_use]
pub fn sync_column(
    items: &[ScannedItem],
    states: &BTreeMap<String, SyncState>,
    rewrites: &BTreeMap<String, RewriteStanding>,
) -> BTreeMap<String, String> {
    items
        .iter()
        .map(|item| {
            let state = if is_draft(item) {
                label(RenderableState::Draft)
            } else {
                sync_label(
                    states.get(&item.id).copied(),
                    item.external_id.as_ref(),
                )
            };
            let rendered = match rewrites.get(&item.id) {
                Some(RewriteStanding::Rewritten) => {
                    format!("{state} · rewritten on push")
                }
                Some(RewriteStanding::Accepted) => {
                    format!("{state} · rewrite accepted")
                }
                None => state.to_owned(),
            };
            (item.id.clone(), rendered)
        })
        .collect()
}

/// How the rewrite a push left on an item stands.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum RewriteStanding {
    Rewritten,
    Accepted,
}

/// The items whose baseline entry carries a rewrite mark, by how each
/// stands.
#[must_use]
pub fn rewrites_on_push(
    items: &[ScannedItem],
    baseline: &Baseline,
) -> BTreeMap<String, RewriteStanding> {
    items
        .iter()
        .filter_map(|item| {
            let Some(Entry::Split(entry)) = baseline.get(&item.id) else {
                return None;
            };
            let standing = if entry.mark().mark()?.is_accepted() {
                RewriteStanding::Accepted
            } else {
                RewriteStanding::Rewritten
            };
            Some((item.id.clone(), standing))
        })
        .collect()
}

/// Assembles the full rendered listing for the resolved and filtered items.
#[must_use]
pub fn render(
    items: &[ScannedItem],
    filter: &Filter,
    labels: Option<&BTreeMap<String, String>>,
    hierarchy: bool,
    scheme: &IdScheme,
) -> String {
    let selected = apply_filter(items, filter, scheme);
    if selected.is_empty() {
        return empty_message(filter);
    }
    let echo = filter_echo(filter, selected.len());
    let body = if hierarchy {
        render_hierarchy(&selected, labels, scheme)
    } else {
        render_table(&selected, labels)
    };
    format!("{echo}\n{body}")
}

/// Resolves configuration, scans, classifies and renders the listing.
#[must_use]
pub fn run(
    start: &Path,
    config: &dyn ConfigAccess,
    registry: &dyn crate::tracker_registry::TrackerRegistry,
    args: &crate::cli::ListArgs,
) -> RunOutcome {
    let root = config_adapters::FileConfigStore::discover_root(start);
    let work_dir = match crate::config::resolve_work_dir(config, &root) {
        Ok(dir) => dir,
        Err(error) => return RunOutcome::Failed(error.to_string()),
    };
    let scheme = match crate::config::announced_scheme(config) {
        Ok(scheme) => scheme,
        Err(error) => return RunOutcome::Failed(error.to_string()),
    };
    if !work_dir.is_dir() {
        return RunOutcome::MissingDirectory {
            message: missing_directory_message(&work_dir),
        };
    }
    let untrusted =
        refuse_untrusted_under(&scheme, &work_dir)
            .err()
            .map(|refusal| {
                format!("warning: {}", refusal.relative_to(&root).warning())
            });

    let scan_result = match scan(&work_dir) {
        Ok(scan_result) => scan_result,
        Err(error) => return RunOutcome::Failed(error.to_string()),
    };
    let mut warnings: Vec<String> =
        untrusted.into_iter().chain(scan_result.warnings).collect();
    if scan_result.items.is_empty() {
        return RunOutcome::EmptyDirectory {
            message: empty_directory_message(&work_dir),
            warnings,
        };
    }

    let filter = Filter {
        status: args.status.clone(),
        kind: args.kind.clone(),
        priority: args.priority.clone(),
        parent: args.parent.clone(),
        tags: args.tags.clone(),
        term: args.term.clone(),
    };

    let sync = sync_listing(config, &root, registry, &scan_result.items);
    warnings.extend(sync.warnings);

    let output = render(
        &scan_result.items,
        &filter,
        sync.labels.as_ref(),
        args.hierarchy,
        &scheme,
    );
    RunOutcome::Rendered { output, warnings }
}

fn is_draft(item: &ScannedItem) -> bool {
    DraftId::parse(&item.id).is_some()
}

/// What the listing shows of the sync record.
#[derive(Default)]
struct SyncListing {
    /// `None` when the Sync column is not rendered: it is rendered once a
    /// sync record exists or any item is a draft.
    labels: Option<BTreeMap<String, String>>,
    warnings: Vec<String>,
}

fn sync_listing(
    config: &dyn ConfigAccess,
    root: &Path,
    registry: &dyn crate::tracker_registry::TrackerRegistry,
    items: &[ScannedItem],
) -> SyncListing {
    let integration =
        crate::config::effective_nonempty(config, "work.integration")
            .unwrap_or_default();
    if let Ok(integrations_root) = crate::sync::integrations_dir(config, root) {
        if !integration.is_empty() {
            let folder = integrations_root.join(&integration);
            let writer = FileCorpusStore::new(&folder);
            let record = BaselineStore::new(
                baseline::path(&integrations_root, &integration),
                &RealFs,
                &writer,
            );
            if record.holds_a_record() {
                let (baseline, warnings) = loaded(&record);
                let states = resolve_states(
                    registry,
                    &integration,
                    &folder,
                    &baseline,
                    items,
                )
                .unwrap_or_default();
                return SyncListing {
                    labels: Some(sync_column(
                        items,
                        &states,
                        &rewrites_on_push(items, &baseline),
                    )),
                    warnings,
                };
            }
        }
    }
    SyncListing {
        labels: items
            .iter()
            .any(is_draft)
            .then(|| sync_column(items, &BTreeMap::new(), &BTreeMap::new())),
        warnings: Vec::new(),
    }
}

/// The record's entries, none when it cannot be read, and a warning for
/// what it has lost.
fn loaded(record: &BaselineStore<'_>) -> (Baseline, Vec<String>) {
    record.load().map_or_else(
        |error| {
            (
                Baseline::read(None).0,
                vec![format!("warning: {}", single_line(&error.to_string()))],
            )
        },
        |(baseline, degradation)| {
            let warnings =
                record_warning(record.path(), &degradation).into_iter();
            (baseline, warnings.collect())
        },
    )
}

fn resolve_states(
    registry: &dyn crate::tracker_registry::TrackerRegistry,
    integration: &str,
    folder: &Path,
    baseline: &Baseline,
    items: &[ScannedItem],
) -> Option<BTreeMap<String, SyncState>> {
    use vcs_adapters::library::InProcessProbe;
    use work_adapters::sync::working_copy_status::VcsWorkingCopyStatus;
    let tracker = registry.resolve(integration).ok()?;
    let status = VcsWorkingCopyStatus::probed_from(folder, &InProcessProbe);
    let locals = local_items(items);
    Some(classify(&locals, tracker.as_ref(), baseline, &status))
}

pub enum RunOutcome {
    Rendered {
        output: String,
        warnings: Vec<String>,
    },
    EmptyDirectory {
        message: String,
        warnings: Vec<String>,
    },
    MissingDirectory {
        message: String,
    },
    Failed(String),
}

#[cfg(test)]
#[allow(clippy::expect_used, clippy::unwrap_used)]
mod tests {
    use std::path::Path;

    use tracker::RemoteIssue;
    use tracker::RemoteTimestamp;
    use tracker_test_support::RecordingTracker;
    use work::sync::Dirtiness;
    use work_adapters::sync::baseline::Entry;

    use super::*;

    fn scheme() -> IdScheme {
        IdScheme::numeric()
    }

    struct AlwaysClean;
    impl WorkingCopyStatus for AlwaysClean {
        fn is_dirty(&self, _path: &Path) -> Dirtiness {
            Dirtiness::Clean
        }
    }

    fn item(id: &str) -> ScannedItem {
        ScannedItem {
            id: id.to_owned(),
            title: Some(format!("Item {id}")),
            kind: Some("story".to_owned()),
            status: Some("draft".to_owned()),
            priority: Some("medium".to_owned()),
            tags: Vec::new(),
            parent: None,
            path: PathBuf::from(format!("/items/{id}.md")),
            external_id: None,
        }
    }

    fn with_external(mut item: ScannedItem, external_id: &str) -> ScannedItem {
        item.external_id = Some(ExternalId::new(external_id.to_owned()));
        item
    }

    #[test]
    fn sync_label_maps_every_state_to_the_skill_vocabulary() {
        let id = ExternalId::new("ENG-1".to_owned());
        assert_eq!(sync_label(Some(SyncState::Synced), Some(&id)), "🟢 synced");
        assert_eq!(sync_label(Some(SyncState::Unsynced), None), "⚪ unsynced");
        assert_eq!(
            sync_label(Some(SyncState::LocallyModified), Some(&id)),
            "🔵 locally modified"
        );
        assert_eq!(
            sync_label(Some(SyncState::RemotelyModified), Some(&id)),
            "🟣 remotely modified"
        );
        assert_eq!(
            sync_label(Some(SyncState::Conflict), Some(&id)),
            "🔴 conflict"
        );
        assert_eq!(label(RenderableState::Draft), "🟠 draft");
    }

    #[test]
    fn remote_absent_and_indeterminate_degrade_to_presence_only() {
        let id = ExternalId::new("ENG-1".to_owned());
        assert_eq!(
            sync_label(Some(SyncState::RemoteAbsent), Some(&id)),
            "🟢 synced"
        );
        assert_eq!(
            sync_label(Some(SyncState::Indeterminate), Some(&id)),
            "🟢 synced"
        );
        assert_eq!(
            sync_label(Some(SyncState::Indeterminate), None),
            "⚪ unsynced"
        );
        assert_eq!(sync_label(None, Some(&id)), "🟢 synced");
        assert_eq!(sync_label(None, None), "⚪ unsynced");
    }

    #[test]
    fn the_table_renders_all_five_status_labels_in_the_sync_column() {
        let items = vec![
            with_external(item("0001"), "ENG-1"),
            with_external(item("0002"), "ENG-2"),
            with_external(item("0003"), "ENG-3"),
            with_external(item("0004"), "ENG-4"),
            item("0005"),
        ];
        let mut states = BTreeMap::new();
        states.insert("0001".to_owned(), SyncState::Synced);
        states.insert("0002".to_owned(), SyncState::LocallyModified);
        states.insert("0003".to_owned(), SyncState::RemotelyModified);
        states.insert("0004".to_owned(), SyncState::Conflict);
        let labels = sync_column(&items, &states, &BTreeMap::new());
        let selected: Vec<&ScannedItem> = items.iter().collect();

        let table = render_table(&selected, Some(&labels));

        assert!(table.contains("| Sync |"), "{table}");
        for expected in [
            "🟢 synced",
            "🔵 locally modified",
            "🟣 remotely modified",
            "🔴 conflict",
            "⚪ unsynced",
        ] {
            assert!(table.contains(expected), "missing {expected} in\n{table}");
        }
    }

    #[test]
    fn the_sync_column_is_absent_without_a_label_map() {
        let items = vec![item("0001")];
        let selected: Vec<&ScannedItem> = items.iter().collect();
        let table = render_table(&selected, None);
        assert!(!table.contains("Sync"), "{table}");
    }

    #[test]
    fn a_column_that_is_absent_for_every_row_is_suppressed() {
        let mut only = item("0001");
        only.priority = None;
        let items = vec![only];
        let selected: Vec<&ScannedItem> = items.iter().collect();
        let table = render_table(&selected, None);
        assert!(!table.contains("Priority"), "{table}");
        assert!(table.contains("Kind"), "{table}");
    }

    #[test]
    fn apply_filter_selects_scanned_items_through_the_configured_scheme() {
        let mut child = item("0043");
        child.parent = Some("work-item:0042".to_owned());
        let orphan = item("0044");
        let items = vec![child, orphan];

        let filter = Filter {
            parent: Some("42".to_owned()),
            ..Filter::default()
        };
        let selected = apply_filter(&items, &filter, &scheme());
        assert_eq!(selected.len(), 1);
        assert_eq!(selected[0].id, "0043");
    }

    #[test]
    fn scan_warns_on_malformed_files_and_excludes_non_items() {
        let dir = tempfile::tempdir().expect("tempdir");
        std::fs::write(
            dir.path().join("0001-good.md"),
            "---\nid: \"0001\"\ntitle: Good\n---\nbody\n",
        )
        .unwrap();
        std::fs::write(dir.path().join("0002-nofm.md"), "no fence here\n")
            .unwrap();
        std::fs::write(
            dir.path().join("0003-unclosed.md"),
            "---\nid: \"0003\"\nnever closed\n",
        )
        .unwrap();
        std::fs::write(
            dir.path().join("readme.md"),
            "---\ntitle: not a work item\n---\nbody\n",
        )
        .unwrap();

        let scan = scan(dir.path()).expect("scan");

        assert_eq!(scan.items.len(), 1);
        assert_eq!(scan.items[0].id, "0001");
        assert!(scan
            .warnings
            .iter()
            .any(|w| w == "0002-nofm.md: skipped — no frontmatter"));
        assert!(scan
            .warnings
            .iter()
            .any(|w| w == "0003-unclosed.md: skipped — unclosed frontmatter"));
    }

    #[test]
    fn scan_parses_tags_and_external_id() {
        let dir = tempfile::tempdir().expect("tempdir");
        std::fs::write(
            dir.path().join("0001.md"),
            "---\nid: \"0001\"\ntags: [backend, api]\nexternal_id: \"ENG-9\"\n\
             ---\nbody\n",
        )
        .unwrap();
        std::fs::write(
            dir.path().join("0002.md"),
            "---\nid: \"0002\"\nexternal_id: \"\"\n---\nbody\n",
        )
        .unwrap();

        let scan = scan(dir.path()).expect("scan");

        let first = &scan.items[0];
        assert_eq!(first.tags, vec!["backend", "api"]);
        assert_eq!(
            first.external_id.as_ref().map(ExternalId::as_str),
            Some("ENG-9")
        );
        assert!(scan.items[1].external_id.is_none());
    }

    #[test]
    fn scan_reads_a_title_the_frontmatter_escapes_as_written() {
        let dir = tempfile::tempdir().expect("tempdir");
        std::fs::write(
            dir.path().join("0001.md"),
            "---\nid: \"0001\"\ntitle: \"Say \\\"hi\\\" to C:\\\\temp\"\n\
             ---\nbody\n",
        )
        .unwrap();

        let scan = scan(dir.path()).expect("scan");

        assert_eq!(
            scan.items[0].title.as_deref(),
            Some(r#"Say "hi" to C:\temp"#)
        );
    }

    #[test]
    fn scan_still_titles_an_item_whose_frontmatter_is_not_valid_yaml() {
        let dir = tempfile::tempdir().expect("tempdir");
        std::fs::write(
            dir.path().join("0001.md"),
            "---\nid: \"0001\"\ntitle: \"Unterminated\n---\nbody\n",
        )
        .unwrap();

        let scan = scan(dir.path()).expect("scan");

        assert_eq!(scan.items[0].title.as_deref(), Some("Unterminated"));
    }

    #[test]
    fn scan_lists_items_in_the_drafts_directory() {
        let dir = tempfile::tempdir().expect("tempdir");
        std::fs::create_dir_all(dir.path().join("drafts")).unwrap();
        std::fs::write(
            dir.path().join("0001-a.md"),
            "---\nid: \"0001\"\n---\nbody\n",
        )
        .unwrap();
        std::fs::write(
            dir.path().join("drafts/draft-k7mq3x-b.md"),
            "---\nid: \"draft-k7mq3x\"\n---\nbody\n",
        )
        .unwrap();

        let ids: Vec<String> = scan(dir.path())
            .expect("scan")
            .items
            .into_iter()
            .map(|item| item.id)
            .collect();

        assert_eq!(ids, vec!["0001", "draft-k7mq3x"]);
    }

    #[test]
    fn the_sync_column_reads_draft_for_a_draft_only() {
        let items = vec![
            with_external(item("0001"), "ENG-1"),
            item("0002"),
            item("draft-k7mq3x"),
        ];
        let states =
            BTreeMap::from([("draft-k7mq3x".to_owned(), SyncState::Synced)]);

        let column = sync_column(&items, &states, &BTreeMap::new());

        assert_eq!(column["0001"], "🟢 synced");
        assert_eq!(column["0002"], "⚪ unsynced");
        assert_eq!(column["draft-k7mq3x"], "🟠 draft");
    }

    #[test]
    fn list_shows_a_marked_item_as_rewritten_on_push() {
        let unmarked = "\"digest_recipe\":1,\"local_body_hash\":\"b\",\
            \"local_fields_hash\":\"f\",\"local_frontmatter_hash\":\"m\",\
            \"local_hash\":\"l\",\"local_synced_at\":0,\
            \"remote_body_hash\":\"rb\",\"remote_fields_hash\":\"rf\",\
            \"remote_hash\":\"r\",\"remote_updated_at\":\"\"";
        let (baseline, _) = Baseline::read(Some(&format!(
            "{{\"timestamp\":0,\"items\":{{\
             \"0001\":{{{unmarked},\"rewritten_on_push\":{{\"lines\":[{{\
             \"section\":\"Notes\",\"sent\":\"a\",\"stored\":\"b\"}}],\
             \"more\":0,\
        \"digest\":\"earlier\",\"sections\":[\"Notes\"]}}}},\"0002\":{{{unmarked}}},\
             \"0003\":{{{unmarked},\"rewritten_on_push\":{{\"accepted\":true,\
             \"lines\":[{{\"section\":\"Notes\",\"sent\":\"a\",\"stored\":\"b\"}}],\
             \"more\":0,\
        \"digest\":\"earlier\",\"sections\":[\"Notes\"]}}}}}}}}"
        )));
        let items = vec![
            with_external(item("0001"), "ENG-1"),
            with_external(item("0002"), "ENG-2"),
            with_external(item("0003"), "ENG-3"),
        ];
        let states = BTreeMap::from([
            ("0001".to_owned(), SyncState::Synced),
            ("0002".to_owned(), SyncState::Synced),
            ("0003".to_owned(), SyncState::Synced),
        ]);

        let column =
            sync_column(&items, &states, &rewrites_on_push(&items, &baseline));

        assert_eq!(column["0001"], "🟢 synced · rewritten on push");
        assert_eq!(column["0002"], "🟢 synced");
        assert_eq!(column["0003"], "🟢 synced · rewrite accepted");
    }

    struct NoTracker;

    impl crate::tracker_registry::TrackerRegistry for NoTracker {
        fn resolve(
            &self,
            _name: &str,
        ) -> Result<
            Box<dyn RemoteTracker>,
            crate::tracker_registry::SelectionError,
        > {
            Err(crate::tracker_registry::SelectionError::Unset)
        }
    }

    fn integrated_repo(items: &[(&str, &str)]) -> tempfile::TempDir {
        repo_under("  integration: jira\n", items)
    }

    fn tracker_owned_repo(items: &[(&str, &str)]) -> tempfile::TempDir {
        repo_under("  integration: jira\n  id_pattern: \"{tracker}\"\n", items)
    }

    fn repo_under(work: &str, items: &[(&str, &str)]) -> tempfile::TempDir {
        let dir = tempfile::tempdir().expect("tempdir");
        std::fs::create_dir(dir.path().join(".git")).unwrap();
        std::fs::create_dir_all(dir.path().join(".accelerator")).unwrap();
        std::fs::write(
            dir.path().join(".accelerator/config.md"),
            format!("---\nwork:\n{work}---\n"),
        )
        .unwrap();
        for (relative, id) in items {
            let path = dir.path().join("meta/work").join(relative);
            std::fs::create_dir_all(path.parent().unwrap()).unwrap();
            std::fs::write(
                path,
                format!("---\nid: \"{id}\"\ntitle: \"T\"\n---\nbody\n"),
            )
            .unwrap();
        }
        dir
    }

    fn listed(dir: &Path) -> String {
        listing(dir).0
    }

    fn listing(dir: &Path) -> (String, Vec<String>) {
        let composed = config_adapters::compose(
            dir,
            config_adapters::LegacyPolicy::Reject,
        )
        .expect("compose the test config");
        let args = crate::cli::ListArgs {
            status: None,
            kind: None,
            priority: None,
            parent: None,
            tags: Vec::new(),
            hierarchy: false,
            term: None,
        };
        match run(dir, &composed.service, &NoTracker, &args) {
            RunOutcome::Rendered { output, warnings } => (output, warnings),
            _ => unreachable!("the listing renders"),
        }
    }

    fn header(listing: &str) -> &str {
        listing
            .lines()
            .find(|line| line.starts_with("| ID"))
            .expect("the listing renders a table header")
    }

    #[test]
    fn with_no_baseline_and_no_draft_the_sync_column_is_absent() {
        let repo = integrated_repo(&[("0001-a.md", "0001")]);

        let listing = listed(repo.path());

        assert!(!header(&listing).contains("Sync"), "{listing}");
    }

    #[test]
    fn with_a_baseline_the_sync_column_is_present() {
        let repo = integrated_repo(&[("0001-a.md", "0001")]);
        let baseline = repo
            .path()
            .join(".accelerator/state/integrations/jira/last-sync.json");
        std::fs::create_dir_all(baseline.parent().unwrap()).unwrap();
        std::fs::write(&baseline, "{}").unwrap();

        let listing = listed(repo.path());

        assert!(header(&listing).contains("Sync"), "{listing}");
    }

    fn seed_record(repo: &Path, relative: &str, content: &str) -> PathBuf {
        let path = repo
            .join(".accelerator/state/integrations/jira")
            .join(relative);
        std::fs::create_dir_all(path.parent().unwrap()).unwrap();
        std::fs::write(&path, content).unwrap();
        path
    }

    #[test]
    fn a_document_with_conflict_markers_is_named_and_every_item_is_listed() {
        let repo =
            integrated_repo(&[("0001-a.md", "0001"), ("0002-b.md", "0002")]);
        let record = seed_record(
            repo.path(),
            "last-sync.json",
            "<<<<<<< ours\n{}\n=======\n{}\n>>>>>>> theirs\n",
        );

        let (listing, warnings) = listing(repo.path());

        assert_eq!(warnings.len(), 1, "{warnings:?}");
        assert!(
            warnings[0].starts_with(&format!(
                "warning: {} could not be parsed",
                record.display()
            )),
            "{warnings:?}"
        );
        assert!(header(&listing).contains("Sync"), "{listing}");
        assert!(listing.contains("| 0001"), "{listing}");
        assert!(listing.contains("| 0002"), "{listing}");
    }

    #[test]
    fn a_record_that_cannot_be_read_is_named_and_every_item_is_listed() {
        use std::os::unix::fs::PermissionsExt as _;
        let repo = integrated_repo(&[("0001-a.md", "0001")]);
        let record = seed_record(repo.path(), "last-sync.json", "{}");
        std::fs::set_permissions(
            &record,
            std::fs::Permissions::from_mode(0o000),
        )
        .unwrap();

        let (listing, warnings) = listing(repo.path());

        assert_eq!(warnings.len(), 1, "{warnings:?}");
        assert!(warnings[0].contains("last-sync.json"), "{warnings:?}");
        assert!(header(&listing).contains("Sync"), "{listing}");
        assert!(listing.contains("| 0001"), "{listing}");
    }

    #[test]
    fn with_a_draft_and_no_baseline_the_sync_column_is_present() {
        let repo = tracker_owned_repo(&[
            ("drafts/draft-k7mq3x-b.md", "draft-k7mq3x"),
            ("drafts/draft-m4np8q-c.md", "draft-m4np8q"),
        ]);

        let listing = listed(repo.path());

        assert!(header(&listing).contains("Sync"), "{listing}");
        assert!(listing.contains("🟠 draft"), "{listing}");
    }

    #[test]
    fn a_draft_in_the_canonical_directory_is_listed_as_a_draft() {
        let repo = tracker_owned_repo(&[
            ("drafts/draft-m4np8q-a.md", "draft-m4np8q"),
            ("draft-k7mq3x-b.md", "draft-k7mq3x"),
        ]);

        let listing = listed(repo.path());

        let draft_row = listing
            .lines()
            .find(|line| line.contains("draft-k7mq3x"))
            .expect("the misplaced draft is listed");
        assert!(draft_row.contains("🟠 draft"), "{listing}");
    }

    fn write_item(dir: &Path, id: &str, body: &str) -> PathBuf {
        let path = dir.join(format!("{id}.md"));
        std::fs::write(&path, format!("---\nid: \"{id}\"\n---\n{body}\n"))
            .unwrap();
        path
    }

    #[test]
    fn classify_reports_synced_unsynced_and_locally_modified() {
        let dir = tempfile::tempdir().expect("tempdir");
        let synced_path = write_item(dir.path(), "0001", "unchanged body");
        let modified_path = write_item(dir.path(), "0002", "changed body");
        let unsynced_path = write_item(dir.path(), "0003", "no remote");

        let synced_content = std::fs::read_to_string(&synced_path).unwrap();
        let synced_hash =
            work_adapters::sync::digest::local(&synced_content).unwrap();

        let stamp = RemoteTimestamp::Reported("2026-06-01".to_owned());
        let tracker = RecordingTracker::holding(vec![
            (
                ExternalId::new("ENG-1".to_owned()),
                RemoteIssue {
                    key: ExternalId::new("ENG-1".to_owned()),
                    updated: stamp.clone(),
                    body: "Item\nunchanged body\n".to_owned(),
                },
            ),
            (
                ExternalId::new("ENG-2".to_owned()),
                RemoteIssue {
                    key: ExternalId::new("ENG-2".to_owned()),
                    updated: stamp.clone(),
                    body: "Item\nremote body\n".to_owned(),
                },
            ),
        ]);

        let mut baseline = Baseline::read(None).0;
        baseline.seed(
            "0001",
            Entry::persisted_legacy(
                stamp.clone(),
                "unused".to_owned(),
                synced_hash,
                0,
            ),
        );
        let recorded_before_the_edit =
            BaselineDigester::new(&tracker::PlainDialect, &CommonMarkBody)
                .digests(
                    "---\nid: \"0002\"\n---\nearlier body\n",
                    Some("Item\nremote body\n"),
                )
                .unwrap();
        baseline.seed(
            "0002",
            Entry::recorded(
                work_adapters::sync::baseline::SyncStamps {
                    remote_updated_at: stamp,
                    local_synced_at: 0,
                },
                recorded_before_the_edit,
            ),
        );

        let items = vec![
            LocalItem {
                id: "0001".to_owned(),
                path: synced_path,
                external_id: Some(ExternalId::new("ENG-1".to_owned())),
            },
            LocalItem {
                id: "0002".to_owned(),
                path: modified_path,
                external_id: Some(ExternalId::new("ENG-2".to_owned())),
            },
            LocalItem {
                id: "0003".to_owned(),
                path: unsynced_path,
                external_id: None,
            },
        ];

        let states = classify(&items, &tracker, &baseline, &AlwaysClean);

        assert_eq!(states.get("0001"), Some(&SyncState::Synced));
        assert_eq!(states.get("0002"), Some(&SyncState::LocallyModified));
        assert_eq!(states.get("0003"), Some(&SyncState::Unsynced));
    }

    #[test]
    fn an_unclassifiable_item_keeps_every_other_label() {
        let dir = tempfile::tempdir().expect("tempdir");
        let stamp = RemoteTimestamp::Reported("2026-06-01".to_owned());
        let key = ExternalId::new("ENG-1".to_owned());
        let tracker = RecordingTracker::holding(vec![(
            key.clone(),
            RemoteIssue {
                key: key.clone(),
                updated: stamp.clone(),
                body: "Item\nbody\n".to_owned(),
            },
        )]);
        let mut baseline = Baseline::read(None).0;
        baseline.seed(
            "0001",
            Entry::persisted_legacy(
                stamp,
                "unused".to_owned(),
                "unused".to_owned(),
                0,
            ),
        );
        let items = vec![
            LocalItem {
                id: "0001".to_owned(),
                path: dir.path().join("0001-vanished.md"),
                external_id: Some(key),
            },
            LocalItem {
                id: "0002".to_owned(),
                path: write_item(dir.path(), "0002", "body"),
                external_id: None,
            },
        ];

        let states = classify(&items, &tracker, &baseline, &AlwaysClean);

        assert_eq!(states.get("0001"), None);
        assert_eq!(states.get("0002"), Some(&SyncState::Unsynced));
    }

    struct UnusedAuthor;

    impl work_adapters::sync::create::LocalAuthor for UnusedAuthor {
        fn author_from_remote(
            &self,
            _issue: &work_adapters::sync::create::DiscoveredIssue,
        ) -> Result<
            work_adapters::sync::create::AuthoredLocal,
            work_adapters::sync::create::AuthorError,
        > {
            unreachable!("a preview authors nothing")
        }

        fn link_external_id(
            &self,
            _path: &Path,
            _external_id: &ExternalId,
        ) -> Result<(), work_adapters::sync::create::AuthorError> {
            unreachable!("a preview links nothing")
        }
    }

    struct NoRecoveryLabels;

    impl work_adapters::sync::recovery_label::RecoveryLabels for NoRecoveryLabels {
        fn label_for(
            &self,
            _id: &str,
            _epoch: u64,
        ) -> Option<work_adapters::sync::recovery_label::RecoveryLabel>
        {
            unreachable!("a preview keeps no edits")
        }
    }

    struct FixedClock;

    impl work::sync::RunClock for FixedClock {
        fn run_start_epoch(&self) -> Result<u64, kernel::Error> {
            Ok(1_700_000_000)
        }
    }

    /// Each item's state as `work sync --preview` reports it.
    fn previewed_states(
        dir: &Path,
        items: &[LocalItem],
        tracker: &RecordingTracker,
        baseline: &Baseline,
    ) -> BTreeMap<String, SyncState> {
        let baseline_path = dir.join("last-sync.json");
        std::fs::write(&baseline_path, baseline.render()).unwrap();
        let writer = corpus_adapters::FileCorpusStore::new(dir);
        let mut store = work_adapters::sync::baseline_store::BaselineStore::new(
            baseline_path,
            &corpus_adapters::RealFs,
            &writer,
        );
        let previewed = work_adapters::sync::run::run(
            &work_adapters::sync::run::SyncPorts {
                tracker,
                parser: &CommonMarkBody,
                status: &AlwaysClean,
                files: work_adapters::sync::files::SyncFiles {
                    work_items: &writer,
                    integration_state: &writer,
                    file_locks: &corpus_adapters::LockdirLock::new(dir),
                    recovery: &corpus_adapters::FileRecoveryCopies::new(
                        dir, dir,
                    ),
                    tracking: &vcs_adapters::InProcessTracking,
                },
                clock: &FixedClock,
                author: &UnusedAuthor,
                recovery_labels: &NoRecoveryLabels,
            },
            &mut store,
            &work_adapters::sync::run::SyncRequest {
                corpus: items,
                inventory: &work_adapters::sync::fetch::inventory_of(items),
                selection: work_adapters::sync::run::ItemSelection::All,
                direction: SyncDirection::Bidirectional,
                strategy: RetrievalStrategy::Bulk,
                resolutions: &BTreeMap::new(),
                pending_push_orders: &BTreeMap::new(),
                max_pulls: tracker::Ceiling::Unlimited,
                max_pushes: tracker::Ceiling::Unlimited,
                mode: work_adapters::sync::run::RunMode::Preview,
                integrations_root: dir,
                integration: "linear",
                promote: false,
                scope: tracker::SearchScope::default(),
            },
        )
        .unwrap_or_else(|_| unreachable!("the preview runs"));
        previewed
            .reported
            .into_iter()
            .map(|item| (item.planned.id().to_owned(), item.planned.state()))
            .collect()
    }

    #[test]
    fn work_list_and_sync_preview_report_the_same_state() {
        let dir = tempfile::tempdir().expect("tempdir");
        let stamp = RemoteTimestamp::Reported("2026-06-01".to_owned());
        let held = |index: usize, body: &str| {
            let key = ExternalId::new(format!("ENG-{index}"));
            (
                key.clone(),
                RemoteIssue {
                    key,
                    updated: stamp.clone(),
                    body: format!("Item\n{body}\n"),
                },
            )
        };
        let tracker = RecordingTracker::holding(vec![
            held(1, "unchanged body"),
            held(2, "remote body"),
        ]);
        let items: Vec<LocalItem> = [
            ("0001", "unchanged body", Some("ENG-1")),
            ("0002", "changed body", Some("ENG-2")),
            ("0003", "no remote", None),
        ]
        .into_iter()
        .map(|(id, body, external)| LocalItem {
            id: id.to_owned(),
            path: write_item(dir.path(), id, body),
            external_id: external.map(|key| ExternalId::new(key.to_owned())),
        })
        .collect();
        let mut baseline = Baseline::read(None).0;
        for (id, local) in [
            (
                "0001",
                work_adapters::sync::digest::local(
                    &std::fs::read_to_string(&items[0].path).unwrap(),
                )
                .unwrap(),
            ),
            ("0002", "a-different-hash".to_owned()),
        ] {
            baseline.seed(
                id,
                Entry::persisted_legacy(
                    stamp.clone(),
                    "unused".to_owned(),
                    local,
                    0,
                ),
            );
        }
        let listed = classify(&items, &tracker, &baseline, &AlwaysClean);
        let reported =
            previewed_states(dir.path(), &items, &tracker, &baseline);

        assert_eq!(listed, reported);
        assert_eq!(listed.get("0001"), Some(&SyncState::Synced));
    }

    #[test]
    fn an_all_indeterminate_read_degrades_to_presence_only() {
        let dir = tempfile::tempdir().expect("tempdir");
        let path = write_item(dir.path(), "0001", "body");
        let tracker = RecordingTracker::truncating(
            Vec::new(),
            vec![ExternalId::new("ENG-1".to_owned())],
        );
        let baseline = Baseline::read(None).0;
        let scanned = vec![with_external(
            ScannedItem {
                path,
                ..item("0001")
            },
            "ENG-1",
        )];
        let items = local_items(&scanned);

        let states = classify(&items, &tracker, &baseline, &AlwaysClean);

        assert_eq!(
            sync_label(
                states.get("0001").copied(),
                scanned[0].external_id.as_ref()
            ),
            "🟢 synced"
        );
    }

    #[test]
    fn filter_echo_wording_matches_the_skill() {
        assert_eq!(
            filter_echo(&Filter::default(), 29),
            "All work items (29 total)"
        );
        assert_eq!(
            filter_echo(
                &Filter {
                    status: Some("draft".to_owned()),
                    ..Filter::default()
                },
                3
            ),
            "Filter: status=draft (3 matches)"
        );
        assert_eq!(
            filter_echo(
                &Filter {
                    parent: Some("0042".to_owned()),
                    ..Filter::default()
                },
                2
            ),
            "Children of 0042 (2 matches)"
        );
    }

    #[test]
    fn empty_and_directory_messages_match_the_skill() {
        assert_eq!(
            empty_message(&Filter {
                kind: Some("epic".to_owned()),
                ..Filter::default()
            }),
            "No work items matched: kind=epic."
        );
        let title_only = empty_message(&Filter {
            term: Some("nope".to_owned()),
            ..Filter::default()
        });
        assert!(title_only.starts_with("No work items matched: title~nope."));
        assert!(title_only.contains("Tip: to filter by field value"));
        assert_eq!(
            missing_directory_message(Path::new("meta/work")),
            "Work items directory `meta/work` not found. Check the \
             `paths.work` configuration or run `/create-work-item` to create \
             the first work item."
        );
        assert_eq!(
            empty_directory_message(Path::new("meta/work")),
            "No work items found in `meta/work`."
        );
    }

    #[test]
    fn the_hierarchy_nests_children_and_marks_orphans() {
        let mut parent = item("0042");
        parent.title = Some("Epic".to_owned());
        parent.kind = Some("epic".to_owned());
        parent.status = Some("ready".to_owned());
        let mut child = item("0043");
        child.parent = Some("work-item:0042".to_owned());
        let mut orphan = item("0044");
        orphan.parent = Some("work-item:9999".to_owned());
        let items = vec![parent, child, orphan];
        let selected: Vec<&ScannedItem> = items.iter().collect();

        let tree = render_hierarchy(&selected, None, &scheme());

        assert!(
            tree.contains("0042 — Epic (kind: epic, status: ready)"),
            "{tree}"
        );
        assert!(tree.contains("└── 0043 — Item 0043"), "{tree}");
        assert!(
            tree.contains("0044 — Item 0044 (kind: story, status: draft) (parent 9999 not found)"),
            "{tree}"
        );
    }

    #[test]
    fn a_parent_cycle_renders_flat_with_a_marker() {
        let mut a = item("0001");
        a.parent = Some("work-item:0002".to_owned());
        let mut b = item("0002");
        b.parent = Some("work-item:0001".to_owned());
        let items = vec![a, b];
        let selected: Vec<&ScannedItem> = items.iter().collect();

        let tree = render_hierarchy(&selected, None, &scheme());

        assert!(
            tree.contains(
                "0001 — Item 0001 (kind: story, status: draft) (cycle)"
            ),
            "{tree}"
        );
        assert!(
            tree.contains(
                "0002 — Item 0002 (kind: story, status: draft) (cycle)"
            ),
            "{tree}"
        );
    }

    #[test]
    fn an_item_beneath_a_cycle_nests_under_its_cyclic_parent() {
        let mut a = item("0001");
        a.parent = Some("work-item:0002".to_owned());
        let mut b = item("0002");
        b.parent = Some("work-item:0001".to_owned());
        let mut beneath = item("0003");
        beneath.parent = Some("work-item:0001".to_owned());
        let items = vec![a, b, beneath];
        let selected: Vec<&ScannedItem> = items.iter().collect();

        let tree = render_hierarchy(&selected, None, &scheme());

        assert_eq!(
            tree,
            "0001 — Item 0001 (kind: story, status: draft) (cycle)\n  \
             └── 0003 — Item 0003 (kind: story, status: draft)\n\
             0002 — Item 0002 (kind: story, status: draft) (cycle)"
        );
    }

    #[test]
    fn the_hierarchy_appends_sync_labels() {
        let mut parent = item("0042");
        parent.external_id = Some(ExternalId::new("ENG-1".to_owned()));
        let items = vec![parent];
        let selected: Vec<&ScannedItem> = items.iter().collect();
        let mut labels = BTreeMap::new();
        labels.insert("0042".to_owned(), "🟢 synced".to_owned());

        let tree = render_hierarchy(&selected, Some(&labels), &scheme());

        assert!(tree.ends_with("🟢 synced"), "{tree}");
    }
}
