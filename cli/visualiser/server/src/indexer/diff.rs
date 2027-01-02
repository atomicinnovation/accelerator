use super::{
    pair_case_only_renames, AssetRecord, HashMap, HashSet, IndexEntry, Path,
    PathBuf, SetPlacement,
};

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

    pub(super) fn between(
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

    pub(super) fn sets_losing_members(&self) -> impl Iterator<Item = &Path> {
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
pub(super) fn changes_between<T: Clone>(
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

pub(super) struct PathSplit<T> {
    changed: Vec<Change<T>>,
    added: Vec<T>,
    removed: Vec<T>,
}

pub(super) fn split_by_path<T: Clone>(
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

pub(super) async fn hand_on_refreshed(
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
