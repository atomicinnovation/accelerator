//! `GET /api/events` — SSE stream of the index and template changes.

use std::convert::Infallible;
use std::sync::Arc;

use axum::{
    extract::State,
    response::{
        sse::{Event, KeepAlive, Sse},
        IntoResponse,
    },
};
use tokio::sync::broadcast;
use tokio_stream::wrappers::errors::BroadcastStreamRecvError;
use tokio_stream::wrappers::BroadcastStream;
use tokio_stream::{Stream, StreamExt as _};

use crate::server::AppState;
use crate::sse_hub::SsePayload;

pub async fn events(State(state): State<Arc<AppState>>) -> impl IntoResponse {
    let stream =
        payloads_for(state.sse_hub.subscribe()).filter_map(|payload| {
            let data = serde_json::to_string(&payload).ok()?;
            Some(Ok::<Event, Infallible>(Event::default().data(data)))
        });
    Sse::new(stream).keep_alive(KeepAlive::default())
}

fn payloads_for(
    rx: broadcast::Receiver<SsePayload>,
) -> impl Stream<Item = SsePayload> {
    BroadcastStream::new(rx).map(|received| match received {
        Ok(payload) => payload,
        Err(BroadcastStreamRecvError::Lagged(missed)) => {
            tracing::warn!(
                missed,
                "SSE subscriber lagged; telling it to resync"
            );
            SsePayload::Resync
        }
    })
}

#[cfg(test)]
mod tests {
    use crate::server::AppState;
    use crate::sse_hub::SsePayload;
    use axum::body::Body;
    use axum::http::{Request, StatusCode};
    use corpus::DocTypeKey;
    use std::sync::Arc;
    use tower::ServiceExt;

    async fn minimal_state() -> Arc<AppState> {
        let tmp = tempfile::tempdir().unwrap();
        let cfg = crate::config::Config {
            plugin_root: tmp.path().to_path_buf(),
            plugin_version: "test".into(),
            project_root: tmp.path().to_path_buf(),
            tmp_path: tmp.path().to_path_buf(),
            host: "127.0.0.1".into(),
            owner_pid: 0,
            owner_start_time: None,
            log_path: tmp.path().join("server.log"),
            doc_paths: std::collections::HashMap::default(),
            doc_types: Some(crate::test_support::assembled_catalogue()),
            set_presenters: None,
            templates: std::collections::HashMap::default(),
            work_item: crate::config::WorkItemScheme::Default,
            kanban_columns: None,
            idle_timeout: None,
            editor: None,
            editor_project: None,
        };
        let activity = Arc::new(crate::activity::Activity::new());
        AppState::build(cfg, activity).await.unwrap()
    }

    #[tokio::test]
    async fn a_subscriber_that_falls_behind_is_told_to_resync() {
        use tokio_stream::StreamExt as _;

        let hub = crate::sse_hub::SseHub::new(2);
        let rx = hub.subscribe();
        for n in 0..10 {
            hub.broadcast(SsePayload::DocChanged {
                action: crate::sse_hub::ActionKind::Edited,
                doc_type: DocTypeKey::PLANS,
                path: format!("meta/plans/{n}.md"),
                etag: None,
                timestamp: chrono::Utc::now(),
            });
        }

        let mut payloads = Box::pin(super::payloads_for(rx));

        assert!(matches!(payloads.next().await, Some(SsePayload::Resync)));
        assert!(matches!(
            payloads.next().await,
            Some(SsePayload::DocChanged { .. })
        ));
    }

    #[tokio::test]
    async fn events_endpoint_returns_text_event_stream() {
        let state = minimal_state().await;
        let app = crate::server::build_router(state);

        let response = app
            .oneshot(
                Request::builder()
                    .uri("/api/events")
                    .header("host", "127.0.0.1")
                    .body(Body::empty())
                    .unwrap(),
            )
            .await
            .unwrap();

        assert_eq!(response.status(), StatusCode::OK);
        let ct = response
            .headers()
            .get("content-type")
            .and_then(|v| v.to_str().ok())
            .unwrap_or("");
        assert!(
            ct.starts_with("text/event-stream"),
            "expected text/event-stream, got {ct}",
        );
    }

    #[tokio::test]
    async fn hub_event_arrives_on_sse_stream() {
        use http_body_util::BodyExt as _;

        let state = minimal_state().await;
        let hub = state.sse_hub.clone();
        let app = crate::server::build_router(state);

        let response = app
            .oneshot(
                Request::builder()
                    .uri("/api/events")
                    .header("host", "127.0.0.1")
                    .body(Body::empty())
                    .unwrap(),
            )
            .await
            .unwrap();

        assert_eq!(response.status(), StatusCode::OK);

        hub.broadcast(SsePayload::DocChanged {
            action: crate::sse_hub::ActionKind::Edited,
            doc_type: DocTypeKey::PLANS,
            path: "meta/plans/foo.md".into(),
            etag: Some("sha256-abc".into()),
            timestamp: chrono::Utc::now(),
        });

        let frame = tokio::time::timeout(
            std::time::Duration::from_millis(500),
            response.into_body().frame(),
        )
        .await
        .expect("timed out waiting for first SSE frame")
        .expect("body error")
        .expect("stream ended before first frame");

        let bytes = frame.into_data().expect("expected data frame");
        let text = std::str::from_utf8(&bytes).unwrap();

        assert!(
            text.contains("doc-changed"),
            "SSE frame did not contain 'doc-changed': {text}",
        );
        assert!(text.contains("sha256-abc"), "frame: {text}");
    }
}
