use std::collections::HashMap;
use std::collections::VecDeque;
use std::path::Path;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct MemberPath<'a> {
    pub set_directory: &'a Path,
    pub set_relative_path: &'a str,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct CaseOnlyRename<T> {
    pub from: T,
    pub to: T,
}

/// The removed and added records, with each case-only rename between them
/// paired off and the rest left in their input order.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct CaseOnlyPairing<T> {
    pub renames: Vec<CaseOnlyRename<T>>,
    pub removed: Vec<T>,
    pub added: Vec<T>,
}

impl MemberPath<'_> {
    fn case_folded(&self) -> (String, String) {
        (
            self.set_directory.to_string_lossy().to_ascii_lowercase(),
            self.set_relative_path.to_ascii_lowercase(),
        )
    }
}

/// Pairs each removed record with the first added record whose place in a
/// set differs from its own only in ASCII case.
///
/// The set directory and the set-relative path may each differ in case. On
/// a case-insensitive volume that is one file renamed, not one removed and
/// another added. A record `set_place_of` places in no set is never paired.
#[must_use]
pub fn pair_case_only_renames<T>(
    removed: Vec<T>,
    added: Vec<T>,
    set_place_of: impl for<'t> Fn(&'t T) -> Option<MemberPath<'t>>,
) -> CaseOnlyPairing<T> {
    let mut waiting: HashMap<(String, String), VecDeque<usize>> =
        HashMap::new();
    for (at, record) in added.iter().enumerate() {
        if let Some(place) = set_place_of(record) {
            waiting
                .entry(place.case_folded())
                .or_default()
                .push_back(at);
        }
    }
    let mut unpaired_added: Vec<Option<T>> =
        added.into_iter().map(Some).collect();
    let mut renames = Vec::new();
    let mut unpaired_removed = Vec::new();
    for from in removed {
        let partner = set_place_of(&from)
            .map(|place| place.case_folded())
            .and_then(|key| waiting.get_mut(&key)?.pop_front())
            .and_then(|at| unpaired_added.get_mut(at)?.take());
        match partner {
            Some(to) => renames.push(CaseOnlyRename { from, to }),
            None => unpaired_removed.push(from),
        }
    }
    CaseOnlyPairing {
        renames,
        removed: unpaired_removed,
        added: unpaired_added.into_iter().flatten().collect(),
    }
}

#[cfg(test)]
mod tests {
    use std::path::Path;

    use super::{
        pair_case_only_renames, CaseOnlyPairing, CaseOnlyRename, MemberPath,
    };

    fn at<'a>(
        set_directory: &'a str,
        set_relative_path: &'a str,
    ) -> MemberPath<'a> {
        MemberPath {
            set_directory: Path::new(set_directory),
            set_relative_path,
        }
    }

    fn pair<'a>(
        removed: &[MemberPath<'a>],
        added: &[MemberPath<'a>],
    ) -> CaseOnlyPairing<MemberPath<'a>> {
        pair_case_only_renames(removed.to_vec(), added.to_vec(), |member| {
            Some(*member)
        })
    }

    fn renamed<'a>(
        from: MemberPath<'a>,
        to: MemberPath<'a>,
    ) -> CaseOnlyRename<MemberPath<'a>> {
        CaseOnlyRename { from, to }
    }

    #[test]
    fn a_member_renamed_only_in_case_is_one_rename() {
        let removed = [at("inv", "screenshots/a.png")];
        let added = [at("inv", "screenshots/a.PNG")];

        assert_eq!(
            pair(&removed, &added),
            CaseOnlyPairing {
                renames: vec![renamed(removed[0], added[0])],
                removed: vec![],
                added: vec![],
            }
        );
    }

    #[test]
    fn members_of_different_sets_are_never_paired() {
        let removed = [at("one", "screenshots/a.png")];
        let added = [at("two", "screenshots/a.PNG")];

        assert_eq!(
            pair(&removed, &added),
            CaseOnlyPairing {
                renames: vec![],
                removed: removed.to_vec(),
                added: added.to_vec(),
            }
        );
    }

    #[test]
    fn a_set_directory_renamed_only_in_case_pairs_each_member() {
        let removed = [at("dir/inv", "inventory.md"), at("dir/inv", "a.png")];
        let added = [at("dir/INV", "a.png"), at("dir/INV", "inventory.md")];

        assert_eq!(
            pair(&removed, &added).renames,
            vec![renamed(removed[0], added[1]), renamed(removed[1], added[0]),]
        );
    }

    #[test]
    fn members_whose_names_differ_beyond_case_are_never_paired() {
        let removed = [at("inv", "screenshots/a.png")];
        let added = [at("inv", "screenshots/b.png")];

        assert!(pair(&removed, &added).renames.is_empty());
    }

    #[test]
    fn each_member_is_paired_at_most_once_and_with_the_first_match() {
        let removed = [at("inv", "screenshots/a.png")];
        let added = [
            at("inv", "screenshots/A.png"),
            at("inv", "screenshots/a.PNG"),
        ];

        assert_eq!(
            pair(&removed, &added),
            CaseOnlyPairing {
                renames: vec![renamed(removed[0], added[0])],
                removed: vec![],
                added: vec![added[1]],
            }
        );
    }

    #[test]
    fn every_case_only_rename_in_a_set_is_paired() {
        let removed = [at("inv", "a.png"), at("inv", "b.png")];
        let added = [at("inv", "B.png"), at("inv", "A.png")];

        assert_eq!(
            pair(&removed, &added).renames,
            vec![renamed(removed[0], added[1]), renamed(removed[1], added[0]),]
        );
    }

    #[test]
    fn a_record_outside_every_set_is_never_paired() {
        let removed = vec!["notes/a.md"];
        let added = vec!["notes/A.md"];

        let pairing = pair_case_only_renames(removed, added, |_| None);

        assert_eq!(
            pairing,
            CaseOnlyPairing {
                renames: vec![],
                removed: vec!["notes/a.md"],
                added: vec!["notes/A.md"],
            }
        );
    }
}
