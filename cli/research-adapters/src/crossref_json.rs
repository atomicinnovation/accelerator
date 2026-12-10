//! A Crossref work message, decoded into the domain's typed input.
//!
//! Only the type, container titles, publisher, content domains and the kinds
//! of update notice are read. Each is kept only
//! in the shape Crossref documents, so a null or unexpected value reads as
//! absent, a container title in its place, but a body with no `message`
//! object is undecodable.

use research::sources::crossref::CrossrefWork;
use research::sources::crossref::UnreadableWork;
use research::sources::ports::CrossrefDecoder;
use serde::Deserialize;
use serde_json::Value;

pub struct JsonCrossrefDecoder;

impl CrossrefDecoder for JsonCrossrefDecoder {
    fn work(&self, body: &[u8]) -> Result<CrossrefWork, UnreadableWork> {
        let envelope: Envelope = serde_json::from_slice(body)
            .map_err(|error| UnreadableWork::new(error.to_string()))?;
        let message = envelope.message;
        Ok(CrossrefWork {
            kind: text(message.get("type")),
            container_titles: message
                .get("container-title")
                .and_then(Value::as_array)
                .map(|titles| {
                    titles.iter().map(|title| text(Some(title))).collect()
                })
                .unwrap_or_default(),
            publisher: text(message.get("publisher")),
            content_domains: message
                .get("content-domain")
                .and_then(|declared| declared.get("domain"))
                .and_then(Value::as_array)
                .map(|domains| {
                    domains
                        .iter()
                        .filter_map(|domain| text(Some(domain)))
                        .collect()
                })
                .unwrap_or_default(),
            update_kinds: message
                .get("updated-by")
                .and_then(Value::as_array)
                .map(|updates| {
                    updates
                        .iter()
                        .filter_map(|update| text(update.get("type")))
                        .collect()
                })
                .unwrap_or_default(),
        })
    }
}

#[derive(Deserialize)]
struct Envelope {
    message: serde_json::Map<String, Value>,
}

fn text(value: Option<&Value>) -> Option<String> {
    value.and_then(Value::as_str).map(str::to_owned)
}
