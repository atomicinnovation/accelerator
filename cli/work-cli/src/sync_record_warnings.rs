//! What `work sync` and `work list` say of a damaged sync record.

use std::path::Path;

use work_adapters::sync::baseline::Degradation;

use crate::report_records::single_line;

/// One warning for each part of the record beside `old_document` that reading
/// it had to do without.
pub fn record_warnings(
    old_document: &Path,
    degradations: &[Degradation],
) -> Vec<String> {
    degradations
        .iter()
        .map(|degradation| warning_of(old_document, degradation))
        .collect()
}

fn warning_of(old_document: &Path, degradation: &Degradation) -> String {
    match degradation {
        Degradation::EntryFileUnreadable { path } => format!(
            "warning: {} could not be read; the item has no sync entry, so \
             its two sides are compared afresh. The next sync that settles it \
             replaces the file",
            single_line(&path.display().to_string())
        ),
        Degradation::Unparseable { detail } => format!(
            "warning: {} could not be parsed ({}); entries that are only \
             there are lost. Restore it from the repository's history, or \
             delete it",
            single_line(&old_document.display().to_string()),
            single_line(detail)
        ),
        Degradation::EntriesDiscarded { ids } => format!(
            "warning: baseline entries discarded (malformed): {}",
            single_line(&ids.join(", "))
        ),
    }
}
