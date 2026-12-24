use std::collections::HashMap;
use std::path::{Path, PathBuf};
use std::sync::Arc;

use axum::{
    extract::{Path as AxumPath, State},
    Json,
};
use corpus::set::page::{Bodies, BodyRead};
use futures::stream::{self, StreamExt};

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
    let wanted = needed
        .into_iter()
        .filter_map(|path| {
            let document = documents.get(path.as_str())?.to_path_buf();
            Some((path, document))
        })
        .collect();
    read_bodies(state.file_driver.as_ref(), wanted).await
}

/// Each read blocks on several filesystem calls, so reads overlap up to a
/// bound.
async fn read_bodies(
    driver: &dyn FileDriver,
    documents: Vec<(String, PathBuf)>,
) -> (Bodies, HashMap<String, String>) {
    const READ_CONCURRENCY: usize = 16;
    let read: Vec<(String, BodyRead, Option<String>)> = stream::iter(documents)
        .map(|(path, document)| async move {
            let (body, etag) = body_at(driver, &document).await;
            (path, body, etag)
        })
        .buffered(READ_CONCURRENCY)
        .collect()
        .await;
    let mut bodies = Vec::new();
    let mut etags = HashMap::new();
    for (path, body, etag) in read {
        if let Some(etag) = etag {
            etags.insert(path.clone(), etag);
        }
        bodies.push((path, body));
    }
    (bodies.into_iter().collect(), etags)
}

async fn body_at(
    driver: &dyn FileDriver,
    document: &Path,
) -> (BodyRead, Option<String>) {
    match driver.read(document).await {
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

#[cfg(test)]
mod tests {
    use std::path::{Path, PathBuf};
    use std::pin::Pin;
    use std::time::Duration;

    use corpus::set::page::BodyRead;
    use tokio::sync::Barrier;

    use super::read_bodies;
    use crate::file_driver::{
        FileContent, FileDriver, FileDriverError, FrontmatterPatch, SetListing,
    };
    use corpus::DocTypeKey;

    type Pending<'a, T> = Pin<
        Box<
            dyn std::future::Future<Output = Result<T, FileDriverError>>
                + Send
                + 'a,
        >,
    >;

    struct ReadsThatMeet {
        meeting: Barrier,
    }

    impl FileDriver for ReadsThatMeet {
        fn list(&self, _kind: DocTypeKey) -> Pending<'_, Vec<PathBuf>> {
            unreachable!("a set view only reads bodies")
        }

        fn list_sets(&self, _kind: DocTypeKey) -> Pending<'_, Vec<SetListing>> {
            unreachable!("a set view only reads bodies")
        }

        fn read(&self, _path: &Path) -> Pending<'_, FileContent> {
            Box::pin(async move {
                self.meeting.wait().await;
                Ok(FileContent {
                    bytes: b"body".to_vec(),
                    etag: "sha256-body".to_owned(),
                    mtime_ms: 0,
                    size: 4,
                })
            })
        }

        fn write_frontmatter(
            &self,
            _path: &Path,
            _patch: FrontmatterPatch,
            _if_match: &str,
            _on_committed: Box<dyn FnOnce(&Path) + Send>,
        ) -> Pending<'_, FileContent> {
            unreachable!("a set view only reads bodies")
        }

        fn kind_for_canonical_path(&self, _path: &Path) -> Option<DocTypeKey> {
            None
        }

        fn lies_in_a_set_doc_root(&self, _canonical_path: &Path) -> bool {
            false
        }
    }

    #[tokio::test]
    async fn a_set_view_reads_its_bodies_side_by_side() {
        let driver = ReadsThatMeet {
            meeting: Barrier::new(2),
        };
        let documents = vec![
            ("brief.md".to_owned(), PathBuf::from("/set/brief.md")),
            ("outline.md".to_owned(), PathBuf::from("/set/outline.md")),
        ];

        let (bodies, etags) = tokio::time::timeout(
            Duration::from_secs(5),
            read_bodies(&driver, documents),
        )
        .await
        .expect("each read waits for another to start");

        for path in ["brief.md", "outline.md"] {
            assert_eq!(bodies.body(path), Some(&BodyRead::Read("body".into())));
            assert_eq!(
                etags.get(path).map(String::as_str),
                Some("sha256-body")
            );
        }
    }
}
