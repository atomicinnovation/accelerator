//! Accepting the rewrite a tracker left on an item's last push, so nothing
//! warns of it until a push is rewritten otherwise.

use std::fmt::Display;
use std::fmt::Formatter;
use std::path::Path;
use std::path::PathBuf;

use corpus::scan::FileReader;
use corpus::store::StoreError;
use work::work_item_files::identity_of;
use work::work_item_files::WorkItemFile;

use crate::sync::baseline_store::BaselineStore;
use crate::sync::baseline_store::RewriteAcceptance;

/// Why no rewrite was accepted; nothing was written.
#[derive(Debug)]
pub enum AcceptanceRefused {
    ItemUnread { path: PathBuf, detail: String },
    ItemWithoutId { path: PathBuf },
    NothingMarked { path: PathBuf },
    MarkUnreadable { path: PathBuf },
    Baseline(StoreError),
}

impl Display for AcceptanceRefused {
    fn fmt(&self, formatter: &mut Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::ItemUnread { path, detail } => {
                write!(formatter, "could not read {}: {detail}", path.display())
            }
            Self::ItemWithoutId { path } => write!(
                formatter,
                "{} has no id field in its frontmatter",
                path.display()
            ),
            Self::NothingMarked { path } => write!(
                formatter,
                "{}: no rewrite on push is recorded to accept",
                path.display()
            ),
            Self::MarkUnreadable { path } => write!(
                formatter,
                "{}: a later accelerator release recorded this item's last \
                 push in a form this one cannot read; upgrade to accept its \
                 rewrite",
                path.display()
            ),
            Self::Baseline(error) => write!(formatter, "{error}"),
        }
    }
}

/// Accepts the rewrite the baseline marks on the item at `path`, changing
/// nothing but that mark.
///
/// # Errors
///
/// [`AcceptanceRefused`] when the item cannot be identified, no readable
/// rewrite is marked on it, or the baseline cannot be read or written.
pub fn accept_rewrite(
    path: &Path,
    files: &dyn FileReader,
    baseline: &BaselineStore<'_>,
) -> Result<(), AcceptanceRefused> {
    let unread = |detail: String| AcceptanceRefused::ItemUnread {
        path: path.to_path_buf(),
        detail,
    };
    let content = files
        .read(path)
        .map_err(|error| unread(error.to_string()))?
        .ok_or_else(|| unread("no such file".to_owned()))?;
    let item = identity_of(&WorkItemFile {
        path: path.to_path_buf(),
        content,
    })
    .ok_or_else(|| AcceptanceRefused::ItemWithoutId {
        path: path.to_path_buf(),
    })?;
    match baseline
        .accept_rewrite(&item.id)
        .map_err(AcceptanceRefused::Baseline)?
    {
        RewriteAcceptance::Accepted => Ok(()),
        RewriteAcceptance::NothingMarked => {
            Err(AcceptanceRefused::NothingMarked {
                path: path.to_path_buf(),
            })
        }
        RewriteAcceptance::MarkUnreadable => {
            Err(AcceptanceRefused::MarkUnreadable {
                path: path.to_path_buf(),
            })
        }
    }
}
