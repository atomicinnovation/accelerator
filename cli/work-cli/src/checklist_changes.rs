//! Adapter/binary wiring for the commands that change the checklists of a work
//! item: `work checklists tick`, `untick` and `move`.

use std::path::Path;

use corpus::checklists::BoxState;
use corpus::checklists::SectionReference;
use corpus::AtomicWrite;
use corpus_adapters::checklists::MarkdownSections;
use corpus_adapters::LockdirLock;
use corpus_adapters::RealFs;
use document::Yaml;
use work::checklists::mark_items;
use work::checklists::move_items;
use work::checklists::WorkItemDocuments;
use work_adapters::item_changes::lock_both;
use work_adapters::item_changes::write_move;
use work_adapters::item_changes::ItemChange;
use work_adapters::item_changes::Move;

use crate::checklist_refusals::checklist_refusal;
use crate::checklist_refusals::checklists_changed;
use crate::checklist_refusals::follow_up_is_source;
use crate::checklist_refusals::follow_up_not_a_file;
use crate::checklist_refusals::follow_up_not_an_item;
use crate::checklist_refusals::follow_up_unreadable;
use crate::checklist_refusals::item_is_link;
use crate::checklist_refusals::move_failure;
use crate::checklists::state_code;
use crate::cli::NamedItems;
use crate::item_file::is_one_file;
use crate::item_file::lock;
use crate::item_file::not_locked;
use crate::item_file::read;
use crate::item_file::target_of_link;
use crate::item_file::unreadable;
use crate::item_file::with_directory;
use crate::item_file::work_dir_of;
use crate::refusal::Refusal;

/// Gives the box of each named item `state`, and writes nothing when each has
/// it already. The result is the state code of what was written, not of what
/// the file holds by then: another program may have saved it since.
pub fn mark(
    named: &NamedItems,
    state: BoxState,
    writer: &dyn AtomicWrite,
) -> Result<String, Refusal> {
    let path = &with_directory(&named.path);
    refuse_link(path)?;
    let _guard = lock(path)?;

    let before = read(path)?;
    refuse_another_state(named, &before, path)?;
    let after = mark_items(&before, &named.items, state, &MarkdownSections)
        .map_err(|refusal| checklist_refusal(&refusal, path, None))?;
    if after != before {
        writer
            .write(path, after.as_bytes())
            .map_err(|error| error.to_string())?;
    }
    state_code(&after, path)
}

/// The result is the state code of the source, as [`mark`] gives it.
pub fn move_to_follow_up(
    named: &NamedItems,
    follow_up: &Path,
    target: &SectionReference,
    writer: &dyn AtomicWrite,
) -> Result<String, Refusal> {
    let source = &with_directory(&named.path);
    let follow_up = &with_directory(follow_up);
    if !follow_up.is_file() {
        return Err(follow_up_not_a_file(source, follow_up));
    }
    if is_one_file(source, follow_up)
        .map_err(|error| unreadable(source, &error))?
    {
        return Err(follow_up_is_source(source, follow_up));
    }
    refuse_link(source)?;
    refuse_link(follow_up)?;
    let locks =
        lock_both(source, follow_up, &LockdirLock::new(work_dir_of(source)))
            .map_err(|error| not_locked(&error))?;

    let source_before = read(source)?;
    refuse_another_state(named, &source_before, source)?;
    let before = WorkItemDocuments {
        source: source_before,
        follow_up: read_follow_up(source, follow_up)?,
    };
    let moved = move_items(&before, &named.items, target, &MarkdownSections)
        .map_err(|refusal| {
            checklist_refusal(&refusal, source, Some(follow_up))
        })?;
    write_move(
        &Move {
            source: ItemChange {
                path: source,
                original: &before.source,
                content: &moved.after.source,
            },
            follow_up: ItemChange {
                path: follow_up,
                original: &before.follow_up,
                content: &moved.after.follow_up,
            },
            items: &moved.items,
        },
        &locks,
        &RealFs,
        writer,
    )
    .map_err(|failure| move_failure(&failure, source, follow_up))?;
    state_code(&moved.after.source, source)
}

fn refuse_another_state(
    named: &NamedItems,
    document: &str,
    item: &Path,
) -> Result<(), Refusal> {
    match &named.if_unchanged {
        Some(listed) if *listed != state_code(document, item)? => {
            Err(checklists_changed(item, listed))
        }
        _ => Ok(()),
    }
}

fn refuse_link(item: &Path) -> Result<(), Refusal> {
    target_of_link(item)
        .map_or(Ok(()), |target| Err(item_is_link(item, &target)))
}

fn read_follow_up(source: &Path, follow_up: &Path) -> Result<String, Refusal> {
    let refused =
        |problem: &str| follow_up_unreadable(source, follow_up, problem);
    let content = std::fs::read_to_string(follow_up).map_err(|error| {
        if error.kind() == std::io::ErrorKind::NotFound {
            follow_up_not_a_file(source, follow_up)
        } else {
            refused(&error.to_string())
        }
    })?;
    let split = document::split(&content)
        .map_err(|error| refused(&error.to_string()))?;
    if split.frontmatter.trim().is_empty() {
        return Err(follow_up_not_an_item(source, follow_up));
    }
    match document::parse(&content) {
        Ok(Yaml::Mapping(_)) => Ok(content),
        Ok(_) => Err(refused("frontmatter is not a mapping")),
        Err(error) => Err(refused(&error.to_string())),
    }
}

#[cfg(test)]
mod tests {
    use std::path::PathBuf;

    use corpus::StoreError;

    use super::*;
    use crate::item_file::BesideEachFile;

    type TestError = Box<dyn std::error::Error>;

    const SAVED: &str = "---\nid: 1\n---\n## Checks\n\n- [x] of another\n";

    /// Saves over the file at `path` as soon as it is written.
    struct SavedOver {
        path: PathBuf,
    }

    impl AtomicWrite for SavedOver {
        fn write(&self, path: &Path, bytes: &[u8]) -> Result<(), StoreError> {
            BesideEachFile.write(path, bytes)?;
            if path == self.path {
                BesideEachFile.write(path, SAVED.as_bytes())?;
            }
            Ok(())
        }
    }

    #[test]
    fn a_change_gives_the_state_it_wrote_not_that_of_a_later_save(
    ) -> Result<(), TestError> {
        let dir = tempfile::tempdir()?;
        let path = dir.path().join("0001.md");
        let follow_up = dir.path().join("0002.md");
        let content = "---\nid: 1\n---\n## Checks\n\n- [ ] a\n- [ ] b\n";
        let named = NamedItems {
            path: path.clone(),
            items: vec!["checks:1".parse()?],
            if_unchanged: None,
        };
        let writer = SavedOver { path: path.clone() };
        let failed = |refusal: Refusal| refusal.message;

        std::fs::write(&path, content)?;
        let ticked = mark(&named, BoxState::Ticked, &writer).map_err(failed)?;
        assert_eq!(std::fs::read_to_string(&path)?, SAVED);

        std::fs::write(&path, content)?;
        std::fs::write(&follow_up, "---\nid: 2\n---\n## Later\n")?;
        let moved =
            move_to_follow_up(&named, &follow_up, &"later".parse()?, &writer)
                .map_err(failed)?;
        assert_eq!(std::fs::read_to_string(&path)?, SAVED);

        let state =
            |document: &str| state_code(document, &path).map_err(failed);
        assert_eq!(ticked, state(&content.replace("[ ] a", "[x] a"))?);
        assert_eq!(moved, state(&content.replace("- [ ] a\n", ""))?);
        Ok(())
    }
}
