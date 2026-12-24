//! Linear stores descriptions as Markdown, so a body passes through
//! verbatim but for the characters Linear cannot keep as text.

use markdown::linear::stored_bare;
use tracker::BodyDialect;
use tracker::Unstorable;
use tracker::UnstorableCharacter;

/// The Linear body rules, shared by [`crate::LinearClient`] and sync-baseline
/// realignment so both answer through one implementation.
pub struct LinearBodyDialect;

impl BodyDialect for LinearBodyDialect {
    fn unstorable(&self, body: &str) -> Option<Unstorable> {
        stored_bare(body).map(|stored| Unstorable {
            as_stored: stored.markdown,
            characters: stored
                .lost
                .into_iter()
                .map(|(line, character)| UnstorableCharacter {
                    line,
                    character,
                })
                .collect(),
        })
    }

    fn is_wire_document(&self, _body: &str) -> bool {
        false
    }
}
