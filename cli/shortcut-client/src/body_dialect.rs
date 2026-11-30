//! Shortcut stores descriptions as Markdown, so a body passes through
//! verbatim.

use tracker::BodyDialect;

/// The Shortcut body rules, shared by [`crate::ShortcutClient`] and
/// sync-baseline realignment so both answer through one implementation.
pub struct ShortcutBodyDialect;

impl BodyDialect for ShortcutBodyDialect {
    fn is_wire_document(&self, _body: &str) -> bool {
        false
    }
}
