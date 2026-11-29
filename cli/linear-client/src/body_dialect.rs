//! Linear stores descriptions as Markdown, so a body passes through
//! verbatim.

use tracker::BodyDialect;

/// The Linear body rules, shared by [`crate::LinearClient`] and sync-baseline
/// realignment so both answer through one implementation.
pub struct LinearBodyDialect;

impl BodyDialect for LinearBodyDialect {
    fn is_wire_document(&self, _body: &str) -> bool {
        false
    }
}
