//! The one-component check every file named by a work item's ID shares.

use std::path::Component;
use std::path::Path;

/// Whether `id` is one plain file name, and so cannot lead out of the folder
/// it is joined to.
pub fn is_plain_file_name(id: &str) -> bool {
    let mut components = Path::new(id).components();
    matches!(
        (components.next(), components.next()),
        (Some(Component::Normal(name)), None) if name == id
    )
}
