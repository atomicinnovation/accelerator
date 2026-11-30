use std::collections::HashMap;
use std::path::{Path, PathBuf};

use corpus::resolve::{set_directory_of, EntryKind};
use corpus::set::SetMatcher;
use corpus::DocTypeCatalogue;

use crate::file_driver::resolved_root;

/// Each set type's doc root, as configured and as resolved, so a path
/// reported under either counts as inside it.
#[derive(Debug, Clone)]
pub struct SetDocRoots {
    roots: Vec<SetDocRoot>,
}

#[derive(Debug, Clone)]
struct SetDocRoot {
    path: PathBuf,
    matcher: SetMatcher,
}

/// Where a path falls relative to the set doc roots.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum PathPlacement {
    OutsideTheSetDocRoots,
    InSet(PathBuf),
    Stray,
}

impl SetDocRoots {
    pub fn new(
        doc_types: &DocTypeCatalogue,
        doc_paths: &HashMap<String, PathBuf>,
    ) -> Self {
        let roots = doc_types
            .doc_types()
            .iter()
            .filter(|kind| kind.is_set())
            .filter_map(|&kind| {
                let raw = doc_paths.get(kind.config_path_key()?)?;
                let matcher = doc_types.set_matcher(kind)?;
                Some([
                    SetDocRoot {
                        path: raw.clone(),
                        matcher: matcher.clone(),
                    },
                    SetDocRoot {
                        path: resolved_root(raw),
                        matcher: matcher.clone(),
                    },
                ])
            })
            .flatten()
            .collect();
        Self { roots }
    }

    pub fn contain(&self, path: &Path) -> bool {
        self.root_holding(path).is_some()
    }

    /// `entry` is `None` for a path that has gone, whose kind can no longer
    /// be known, so it is placed as either.
    pub fn place(
        &self,
        path: &Path,
        entry: Option<EntryKind>,
    ) -> PathPlacement {
        let Some(root) = self.root_holding(path) else {
            return PathPlacement::OutsideTheSetDocRoots;
        };
        let Some(type_relative) = type_relative(path, &root.path) else {
            return PathPlacement::Stray;
        };
        let kinds = entry
            .map_or(vec![EntryKind::File, EntryKind::Directory], |kind| {
                vec![kind]
            });
        kinds
            .into_iter()
            .find_map(|kind| {
                set_directory_of(&type_relative, kind, &root.matcher)
            })
            .map_or(PathPlacement::Stray, |set_directory| {
                PathPlacement::InSet(root.path.join(set_directory))
            })
    }

    fn root_holding(&self, path: &Path) -> Option<&SetDocRoot> {
        self.roots.iter().find(|root| path.starts_with(&root.path))
    }
}

fn type_relative(path: &Path, root: &Path) -> Option<String> {
    let names: Option<Vec<&str>> = path
        .strip_prefix(root)
        .ok()?
        .iter()
        .map(std::ffi::OsStr::to_str)
        .collect();
    Some(names?.join("/"))
}
