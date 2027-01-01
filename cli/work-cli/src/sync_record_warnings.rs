//! What `work sync` and `work list` say of a damaged sync record.

use std::path::Path;

use work_adapters::sync::baseline::Degradation;
use work_adapters::sync::baseline_store::unparseable_copy;

use crate::report_records::single_line;

pub fn record_warning(
    record: &Path,
    degradation: &Degradation,
) -> Option<String> {
    match degradation {
        Degradation::None => None,
        Degradation::Unparseable { detail } => Some(format!(
            "warning: {} could not be parsed ({}); treating as empty, so every \
             item is read again and a rewrite accepted with --accept-rewrite \
             must be accepted again. A sync that writes keeps the document as \
             {}",
            single_line(&record.display().to_string()),
            single_line(detail),
            single_line(&unparseable_copy(record).display().to_string())
        )),
        Degradation::EntriesDiscarded { ids } => Some(format!(
            "warning: baseline entries discarded (malformed): {}",
            single_line(&ids.join(", "))
        )),
    }
}
