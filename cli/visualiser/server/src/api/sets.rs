use std::path::Path;
use std::sync::Arc;

use axum::{
    extract::{Path as AxumPath, State},
    Json,
};
use corpus::set::Presentation;
use corpus::DocTypeKey;
use serde::Serialize;

use super::ApiError;
use crate::doc_type_view::PresentationView;
use crate::indexer::{served_path, AssetRecord, IndexEntry, IndexedSet};
use crate::server::AppState;
use crate::set_presenters::ViewLink;

#[derive(Serialize)]
pub(crate) struct SetResponse {
    set: SetSummary,
    root: DocumentInSet,
    members: Vec<SetMember>,
}

#[derive(Serialize)]
struct SetSummary {
    #[serde(rename = "type", with = "crate::doc_type_serde")]
    kind: DocTypeKey,
    id: String,
    directory: String,
    presentation: PresentationView,
    views: Vec<ViewLink>,
}

#[derive(Serialize)]
#[serde(untagged)]
enum SetMember {
    Document(DocumentInSet),
    Asset(AssetInSet),
}

#[derive(Serialize)]
#[serde(tag = "kind", rename = "document", rename_all = "camelCase")]
struct DocumentInSet {
    set_relative_path: String,
    title: String,
    frontmatter: serde_json::Value,
    frontmatter_state: String,
    mtime_ms: i64,
    etag: String,
}

#[derive(Serialize)]
#[serde(tag = "kind", rename = "asset", rename_all = "camelCase")]
struct AssetInSet {
    set_relative_path: String,
    size: u64,
    mtime_ms: i64,
}

impl SetMember {
    fn set_relative_path(&self) -> &str {
        match self {
            Self::Document(document) => &document.set_relative_path,
            Self::Asset(asset) => &asset.set_relative_path,
        }
    }
}

impl DocumentInSet {
    fn of(entry: IndexEntry) -> Option<Self> {
        Some(Self {
            set_relative_path: entry.set_placement()?.set_relative_path.clone(),
            title: entry.title,
            frontmatter: entry.frontmatter.json(),
            frontmatter_state: entry.frontmatter.as_str().to_owned(),
            mtime_ms: entry.mtime_ms,
            etag: entry.etag,
        })
    }
}

impl From<AssetRecord> for SetMember {
    fn from(asset: AssetRecord) -> Self {
        Self::Asset(AssetInSet {
            set_relative_path: asset.placement.set_relative_path,
            size: asset.size,
            mtime_ms: asset.mtime_ms,
        })
    }
}

/// A set the index holds, found by its type's wire token and its id.
pub(crate) struct FoundSet {
    pub kind: DocTypeKey,
    pub presentation: Presentation,
    pub set: IndexedSet,
}

/// # Errors
///
/// [`ApiError::InvalidDocType`] for an unknown wire token, and
/// [`ApiError::NotFound`] naming the set for a type that is not a set type
/// or a set that does not exist.
pub(crate) async fn find_set(
    state: &AppState,
    type_token: &str,
    set_id: &str,
) -> Result<FoundSet, ApiError> {
    let kind = state
        .doc_types
        .from_wire_token(type_token)
        .ok_or_else(|| ApiError::InvalidDocType(type_token.to_owned()))?;
    let not_found = || ApiError::NotFound(set_id.to_owned());
    let matcher = state.doc_types.set_matcher(kind).ok_or_else(not_found)?;
    let set = state
        .indexer
        .indexed_set(kind, set_id)
        .await
        .ok_or_else(not_found)?;
    Ok(FoundSet {
        kind,
        presentation: matcher.presentation(),
        set,
    })
}

pub(crate) async fn set_get(
    State(state): State<Arc<AppState>>,
    AxumPath((type_token, set_id)): AxumPath<(String, String)>,
) -> Result<Json<SetResponse>, ApiError> {
    let FoundSet {
        kind,
        presentation,
        set:
            IndexedSet {
                root,
                members,
                assets,
            },
    } = find_set(&state, &type_token, &set_id).await?;
    let not_found = || ApiError::NotFound(set_id.clone());
    let context = root.set_placement().ok_or_else(not_found)?.context.clone();
    let directory = served_directory_of(&root);
    let root = DocumentInSet::of(root).ok_or_else(not_found)?;

    let mut members: Vec<SetMember> = members
        .into_iter()
        .filter_map(DocumentInSet::of)
        .map(SetMember::Document)
        .chain(assets.into_iter().map(SetMember::from))
        .collect();
    members.sort_by(|a, b| a.set_relative_path().cmp(b.set_relative_path()));

    Ok(Json(SetResponse {
        set: SetSummary {
            kind,
            id: context.set_id.clone(),
            directory,
            presentation: presentation.into(),
            views: state.set_presenters.links_for(kind, &context.set_id),
        },
        root,
        members,
    }))
}

fn served_directory_of(root: &IndexEntry) -> String {
    served_path(root.rel_path.parent().unwrap_or_else(|| Path::new("")))
}
