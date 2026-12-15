//! A set as its owning context reads it: the root and every member
//! document, each with its frontmatter as the corpus parsed it.

use corpus::frontmatter::FrontmatterState;
use corpus::set::page::MemberRecord;
use corpus::set::page::SetSnapshot;

use crate::frontmatter::FrontmatterState as ServedState;
use crate::indexer::{IndexEntry, IndexedSet};

/// The set's snapshot, its members in path order; `None` for a root
/// that is not placed in a set.
pub fn snapshot_of(set: &IndexedSet) -> Option<SetSnapshot> {
    let mut members: Vec<MemberRecord> =
        set.members.iter().filter_map(record_of).collect();
    members.sort_by(|a, b| a.path.cmp(&b.path));
    Some(SetSnapshot {
        set_id: set.root.set_placement()?.context.set_id.clone(),
        root: record_of(&set.root)?,
        members,
    })
}

fn record_of(entry: &IndexEntry) -> Option<MemberRecord> {
    Some(MemberRecord {
        path: entry.set_placement()?.set_relative_path.clone(),
        title: entry.title.clone(),
        frontmatter: frontmatter_of(entry),
    })
}

fn frontmatter_of(entry: &IndexEntry) -> FrontmatterState {
    match &entry.frontmatter {
        ServedState::Parsed(parsed) => {
            FrontmatterState::Parsed(parsed.mapping().as_ref().clone())
        }
        ServedState::Absent => FrontmatterState::Absent,
        ServedState::Malformed => FrontmatterState::Malformed,
    }
}

#[cfg(test)]
mod tests {
    use std::path::PathBuf;

    use corpus::frontmatter::FrontmatterState;
    use corpus::set::page::MemberRecord;
    use corpus::value::{FrontmatterValue, Mapping, Scalar};

    use super::snapshot_of;
    use crate::frontmatter::{
        FrontmatterState as ServedState, ParsedFrontmatter,
    };
    use crate::indexer::{AssetRecord, IndexEntry, IndexedSet, SetPlacement};
    use crate::test_support::{dossier, set_member_for_test};

    fn titled(title: &str) -> Mapping {
        let mut mapping = Mapping::new();
        mapping.push(
            "title".into(),
            FrontmatterValue::Scalar(Scalar::String(title.into())),
        );
        mapping
    }

    fn parsed(entry: IndexEntry, mapping: Mapping) -> IndexEntry {
        IndexEntry {
            frontmatter: ServedState::Parsed(ParsedFrontmatter::of(mapping)),
            ..entry
        }
    }

    fn in_state(entry: IndexEntry, state: ServedState) -> IndexEntry {
        IndexEntry {
            frontmatter: state,
            ..entry
        }
    }

    fn asset(root: &IndexEntry, set_relative_path: &str) -> AssetRecord {
        let placement = root.set_placement().unwrap().clone();
        AssetRecord {
            doc_type: root.r#type,
            path: placement.context.set_directory.join(set_relative_path),
            rel_path: PathBuf::from(set_relative_path),
            placement: SetPlacement {
                set_relative_path: set_relative_path.into(),
                ..placement
            },
            size: 1,
            mtime_ms: 0,
        }
    }

    fn set_of(root: IndexEntry, members: Vec<IndexEntry>) -> IndexedSet {
        let assets = vec![asset(&root, "img/a.png")];
        IndexedSet {
            root,
            members,
            assets,
        }
    }

    fn the_one_member(set: &IndexedSet) -> MemberRecord {
        let snapshot = snapshot_of(set).unwrap();
        assert_eq!(snapshot.members.len(), 1);
        snapshot.members[0].clone()
    }

    #[test]
    fn a_parsed_member_carries_its_frontmatter_as_parsed() {
        let root = dossier("case");
        let member =
            parsed(set_member_for_test(&root, "papers/a.md"), titled("Alpha"));
        let set = set_of(root, vec![member]);

        assert_eq!(
            the_one_member(&set).frontmatter,
            FrontmatterState::Parsed(titled("Alpha"))
        );
    }

    #[test]
    fn an_absent_member_carries_absent_frontmatter() {
        let root = dossier("case");
        let member = in_state(
            set_member_for_test(&root, "papers/a.md"),
            ServedState::Absent,
        );
        let set = set_of(root, vec![member]);

        assert_eq!(the_one_member(&set).frontmatter, FrontmatterState::Absent);
    }

    #[test]
    fn a_malformed_member_carries_malformed_frontmatter() {
        let root = dossier("case");
        let member = in_state(
            set_member_for_test(&root, "papers/a.md"),
            ServedState::Malformed,
        );
        let set = set_of(root, vec![member]);

        assert_eq!(
            the_one_member(&set).frontmatter,
            FrontmatterState::Malformed
        );
    }

    #[test]
    fn a_snapshot_lists_the_root_and_every_member_document_but_no_asset() {
        let root = parsed(dossier("case"), titled("Case"));
        let members = vec![
            parsed(set_member_for_test(&root, "papers/b.md"), titled("B")),
            parsed(set_member_for_test(&root, "papers/a.md"), titled("A")),
        ];
        let set = set_of(root, members);

        let snapshot = snapshot_of(&set).unwrap();

        assert_eq!(
            snapshot.root,
            MemberRecord {
                path: "cover.md".into(),
                title: "case".into(),
                frontmatter: FrontmatterState::Parsed(titled("Case")),
            }
        );
        assert_eq!(
            snapshot.members,
            [
                MemberRecord {
                    path: "papers/a.md".into(),
                    title: "a".into(),
                    frontmatter: FrontmatterState::Parsed(titled("A")),
                },
                MemberRecord {
                    path: "papers/b.md".into(),
                    title: "b".into(),
                    frontmatter: FrontmatterState::Parsed(titled("B")),
                },
            ]
        );
    }

    #[test]
    fn a_snapshot_carries_the_set_id_the_set_response_serves() {
        let root = dossier("case");
        let set_id = root.set_placement().unwrap().context.set_id.clone();
        let set = set_of(root, Vec::new());

        assert_eq!(snapshot_of(&set).unwrap().set_id, set_id);
        assert_eq!(set_id, "case");
    }
}
