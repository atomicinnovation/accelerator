//! Adapter/binary wiring for the commands that change the checklists of a work
//! item: `work checklists tick`, `untick` and `move`.

use std::path::Path;

use corpus::checklists::BoxState;
use corpus::checklists::ItemReference;
use corpus::checklists::SectionReference;
use corpus_adapters::checklists::MarkdownSections;
use corpus_adapters::LockdirLock;
use corpus_adapters::RealFs;
use document::Yaml;
use work::checklists::change_checklists;
use work::checklists::move_items;
use work::checklists::BoxChanges;
use work::checklists::ItemNaming;
use work::checklists::MoveRequest;
use work::checklists::WorkItemDocuments;
use work_adapters::item_changes::lock_both;
use work_adapters::item_changes::write_move;
use work_adapters::item_changes::ItemChange;
use work_adapters::item_changes::Move;

use crate::checklist_refusals::checklist_refusal;
use crate::checklist_refusals::follow_up_is_source;
use crate::checklist_refusals::follow_up_not_a_file;
use crate::checklist_refusals::follow_up_not_an_item;
use crate::checklist_refusals::follow_up_unreadable;
use crate::checklist_refusals::item_is_link;
use crate::checklist_refusals::move_failure;
use crate::cli::NamedItems;
use crate::item_file::is_one_file;
use crate::item_file::lock;
use crate::item_file::not_locked;
use crate::item_file::read;
use crate::item_file::target_of_link;
use crate::item_file::unreadable;
use crate::item_file::with_directory;
use crate::item_file::work_dir_of;
use crate::item_file::write;
use crate::item_file::BesideEachFile;
use crate::refusal::Refusal;

fn numbered(items: &[ItemReference]) -> Vec<work::checklists::ItemReference> {
    items
        .iter()
        .map(|item| work::checklists::ItemReference {
            section: item.section.clone(),
            item: ItemNaming::Number(item.number),
        })
        .collect()
}

/// Gives the box of each named item `state`, and writes nothing when each has
/// it already.
pub fn mark(named: &NamedItems, state: BoxState) -> Result<(), Refusal> {
    let path = &with_directory(&named.path);
    refuse_link(path)?;
    let _guard = lock(path)?;

    let before = read(path)?;
    let (ticks, unticks) = match state {
        BoxState::Ticked => (numbered(&named.items), Vec::new()),
        BoxState::Unticked => (Vec::new(), numbered(&named.items)),
    };
    let after = change_checklists(
        &before,
        &BoxChanges { ticks, unticks },
        &MarkdownSections,
    )
    .map_err(|refusal| checklist_refusal(&refusal, path, None))?;
    if after != before {
        write(path, &after)?;
    }
    Ok(())
}

pub fn move_to_follow_up(
    named: &NamedItems,
    follow_up: &Path,
    target: &SectionReference,
) -> Result<(), Refusal> {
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

    let before = WorkItemDocuments {
        source: read(source)?,
        follow_up: read_follow_up(source, follow_up)?,
    };
    let request = MoveRequest {
        moves: numbered(&named.items),
        target: target.clone(),
        changes: BoxChanges::default(),
    };
    let moved = move_items(&before, &request, &MarkdownSections).map_err(
        |refusal| checklist_refusal(&refusal, source, Some(follow_up)),
    )?;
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
        &BesideEachFile,
    )
    .map_err(|failure| move_failure(&failure, source, follow_up))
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
