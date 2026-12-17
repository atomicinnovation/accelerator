//! The document-type fact: declared doc types with their rules, the
//! catalogue that holds them, and the pure path-inference matcher.

pub mod built_in;
mod catalogue;
mod declaration;
mod infer;
mod library;
mod listing;

pub use crate::doc_type::catalogue::CatalogueError;
pub use crate::doc_type::catalogue::DeclaredSet;
pub use crate::doc_type::catalogue::DocTypeCatalogue;
pub use crate::doc_type::catalogue::Identity;
pub use crate::doc_type::declaration::DocType;
pub use crate::doc_type::declaration::DocTypeKey;
pub use crate::doc_type::infer::infer;
pub use crate::doc_type::library::Facet;
pub use crate::doc_type::library::LibraryPhase;
pub use crate::doc_type::library::LibraryPlacement;
pub use crate::doc_type::listing::FilenameFilter;
pub use crate::doc_type::listing::Listing;

#[cfg(test)]
mod tests {
    use super::{built_in, DocTypeCatalogue, DocTypeKey};
    use crate::set::{Presentation, SetDeclaration, SetShape};

    static STAND_IN_INVENTORY: SetDeclaration = SetDeclaration {
        shape: SetShape {
            root: "index.md",
            member_slots: &[],
        },
        presentation: Presentation::SetPage,
        status_ramp: None,
    };

    static STAND_IN_TOPIC: SetDeclaration = SetDeclaration {
        shape: SetShape {
            root: "index.md",
            member_slots: &[],
        },
        presentation: Presentation::SetPage,
        status_ramp: None,
    };

    #[test]
    fn topic_research_and_design_inventories_differ_only_in_their_sets() {
        let topic = DocTypeKey::TOPIC_RESEARCH;
        let inventory = DocTypeKey::DESIGN_INVENTORIES;
        assert_eq!(
            topic.shown_in_lifecycle_view(),
            inventory.shown_in_lifecycle_view()
        );
        assert_eq!(topic.targets_a_document(), inventory.targets_a_document());
        assert_eq!(topic.clusters_by_slug(), inventory.clusters_by_slug());
        assert_eq!(topic.in_kanban(), inventory.in_kanban());
        assert_eq!(topic.is_virtual(), inventory.is_virtual());

        assert!(topic.is_set() && inventory.is_set());
    }

    #[test]
    fn wire_token_round_trips_for_every_built_in_type(
    ) -> Result<(), super::CatalogueError> {
        let catalogue = DocTypeCatalogue::new(
            built_in::doc_types(),
            &[
                (DocTypeKey::DESIGN_INVENTORIES, &STAND_IN_INVENTORY),
                (DocTypeKey::TOPIC_RESEARCH, &STAND_IN_TOPIC),
            ],
        )?;
        for kind in catalogue.doc_types() {
            assert_eq!(
                catalogue.from_wire_token(kind.wire_token()),
                Some(*kind)
            );
        }
        assert_eq!(catalogue.from_wire_token("bogus"), None);
        Ok(())
    }

    #[test]
    fn templates_is_virtual_and_out_of_lifecycle() {
        assert!(DocTypeKey::TEMPLATES.is_virtual());
        assert_eq!(DocTypeKey::TEMPLATES.config_path_key(), None);
        assert!(!DocTypeKey::TEMPLATES.shown_in_lifecycle_view());
    }

    #[test]
    fn pr_descriptions_carries_three_genuinely_different_names() {
        // The one type whose config key, wire form, and linkage type name all
        // differ. Collapsing any two into one "name" would silently break the
        // other surface, so each is pinned.
        let prs = DocTypeKey::PR_DESCRIPTIONS;
        assert_eq!(prs.config_path_key(), Some("prs"));
        assert_eq!(prs.wire_token(), "pr-descriptions");
        assert_eq!(prs.linkage_type_name(), Some("pr-description"));
    }

    #[test]
    fn root_cause_analyses_is_an_out_of_lifecycle_peer() {
        let rca = DocTypeKey::ROOT_CAUSE_ANALYSES;
        assert_eq!(rca.config_path_key(), Some("research_issues"));
        assert!(!rca.shown_in_lifecycle_view());
        assert!(!rca.clusters_by_slug());
        assert!(!rca.is_virtual());
    }

    #[test]
    fn work_items_is_the_only_kanban_type() {
        for kind in built_in::doc_types() {
            assert_eq!(kind.in_kanban(), *kind == DocTypeKey::WORK_ITEMS);
        }
    }

    #[test]
    fn carries_target_frontmatter_covers_review_and_validation_types() {
        let review_and_validation_types = [
            DocTypeKey::PLAN_REVIEWS,
            DocTypeKey::WORK_ITEM_REVIEWS,
            DocTypeKey::PR_REVIEWS,
            DocTypeKey::VALIDATIONS,
        ];
        for kind in built_in::doc_types() {
            assert_eq!(
                kind.targets_a_document(),
                review_and_validation_types.contains(kind)
            );
        }
    }
}
