use super::{
    non_empty_frontmatter_id, Arc, AssetListing, DocTypeKey, FrontmatterState,
    HashMap, IndexEntry, MemberPath, Path, PathBuf, Serialize,
};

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
    pub(super) fn member_path(&self) -> MemberPath<'_> {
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
pub(super) struct SetWireFields<'a> {
    set_id: Option<&'a str>,
    set_relative_path: Option<&'a str>,
}

pub(super) fn serialize_set_wire_fields<S: serde::Serializer>(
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

pub(super) fn members_in<'a>(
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

pub(super) fn assets_in<'a>(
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

pub(super) fn set_id_of(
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
    pub(super) fn listed(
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

/// Two sets of a type sharing an id each give way to their directory name,
/// until no id is shared. Directory names are unique within a doc root, so
/// giving way always settles.
pub(super) fn settle_set_ids(
    records: &mut [IndexEntry],
    assets: &mut [AssetRecord],
) {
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

pub(super) struct SetIdClaim {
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

pub(super) fn set_directory_of(entry: &IndexEntry) -> Option<String> {
    entry
        .set_placement()?
        .context
        .set_directory
        .file_name()?
        .to_str()
        .map(str::to_owned)
}
