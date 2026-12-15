use std::collections::HashMap;
use std::path::Path;
use std::sync::Arc;

use axum::{
    extract::{Path as AxumPath, State},
    Json,
};
use corpus::set::page::{Bodies, BodyRead};

use super::set_page_wire::SetPageDocumentResponse;
use super::sets::find_set;
use super::ApiError;
use crate::file_driver::FileDriver;
use crate::indexer::IndexedSet;
use crate::server::AppState;
use crate::set_snapshot::snapshot_of;

pub(crate) async fn set_view_get(
    State(state): State<Arc<AppState>>,
    AxumPath((type_token, set_id, name)): AxumPath<(String, String, String)>,
) -> Result<Json<SetPageDocumentResponse>, ApiError> {
    let found = find_set(&state, &type_token, &set_id).await?;
    let presenter = state
        .set_presenters
        .presenter_for(found.kind, &name)
        .ok_or_else(|| {
            ApiError::NotFound(format!("{type_token} has no view {name}"))
        })?;
    let snapshot = snapshot_of(&found.set).ok_or(ApiError::NotFound(set_id))?;
    let (bodies, etags) =
        bodies_of(&state, &found.set, presenter.bodies_needed(&snapshot)).await;
    Ok(Json(SetPageDocumentResponse::of(
        presenter.present(&snapshot, &bodies),
        &etags,
    )))
}

/// A path that is no document of the set is never read.
async fn bodies_of(
    state: &AppState,
    set: &IndexedSet,
    needed: Vec<String>,
) -> (Bodies, HashMap<String, String>) {
    let documents: HashMap<&str, &Path> = std::iter::once(&set.root)
        .chain(&set.members)
        .filter_map(|entry| {
            Some((
                entry.set_placement()?.set_relative_path.as_str(),
                entry.path.as_path(),
            ))
        })
        .collect();
    let mut bodies = Vec::new();
    let mut etags = HashMap::new();
    for path in needed {
        if let Some(document) = documents.get(path.as_str()) {
            let (body, etag) = body_at(state, document).await;
            if let Some(etag) = etag {
                etags.insert(path.clone(), etag);
            }
            bodies.push((path, body));
        }
    }
    (bodies.into_iter().collect(), etags)
}

async fn body_at(
    state: &AppState,
    document: &Path,
) -> (BodyRead, Option<String>) {
    match state.file_driver.read(document).await {
        Ok(content) => {
            let body = String::from_utf8(content.bytes).map_or_else(
                |_| {
                    tracing::warn!(
                        path = %document.display(),
                        "a set view's body is not UTF-8, so it is handed over \
                         unreadable"
                    );
                    BodyRead::Unreadable
                },
                BodyRead::Read,
            );
            (body, Some(content.etag))
        }
        Err(error) => {
            tracing::warn!(
                path = %document.display(),
                %error,
                "a set view's body could not be read, so it is handed over \
                 unreadable"
            );
            (BodyRead::Unreadable, None)
        }
    }
}
