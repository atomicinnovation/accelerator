use super::{
    BTreeMap, DocTypeKey, HashMap, HashSet, IndexDiff, IndexEntry, PathBuf,
};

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
    pub status: Option<String>,
}

impl LatestPreview {
    pub(super) fn from_entry(entry: &IndexEntry, modified_at: i64) -> Self {
        Self {
            title: entry.title.clone(),
            slug: entry.slug.clone(),
            rel_path: entry.rel_path.to_string_lossy().into_owned(),
            modified_at,
            status: entry.status().map(str::to_owned),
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
        "status" => entry.status().map(str::to_owned),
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

pub(super) fn latest_change_of(
    entry: &IndexEntry,
    latest_change_by_set: &HashMap<PathBuf, i64>,
) -> i64 {
    entry
        .set_placement()
        .and_then(|p| latest_change_by_set.get(&p.context.set_directory))
        .copied()
        .unwrap_or(entry.mtime_ms)
}

pub(super) fn latest_change_by_set_of<'a>(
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

/// When each set was last seen to lose a member or asset, which its latest
/// change counts since a removed file leaves no mtime behind.
#[derive(Debug, Clone, Default)]
pub(super) struct RemovalLedger {
    last_removal_observed_ms: HashMap<PathBuf, i64>,
}

impl RemovalLedger {
    pub(super) fn observe(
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

    pub(super) fn observed(&self) -> impl Iterator<Item = (&PathBuf, i64)> {
        self.last_removal_observed_ms
            .iter()
            .map(|(set_directory, at)| (set_directory, *at))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::test_support::{dossier, parsed_frontmatter};

    #[test]
    fn a_latest_preview_carries_its_documents_status() {
        let mut root = dossier("dossier-a");
        root.frontmatter =
            parsed_frontmatter(serde_json::json!({ "status": "outlined" }));

        let preview = LatestPreview::from_entry(&root, 1);

        assert_eq!(preview.status.as_deref(), Some("outlined"));
    }

    #[test]
    fn a_latest_preview_of_a_document_without_a_status_has_none() {
        let mut root = dossier("dossier-a");
        root.frontmatter =
            parsed_frontmatter(serde_json::json!({ "title": "A" }));

        let preview = LatestPreview::from_entry(&root, 1);

        assert_eq!(preview.status, None);
    }
}
