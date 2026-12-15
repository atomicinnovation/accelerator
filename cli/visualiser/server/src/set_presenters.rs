//! The set presenters the server serves views of, each paired with its set
//! type once, when the server is composed.

use std::collections::BTreeMap;
use std::sync::Arc;

use corpus::set::page::SetPresenter;
use corpus::DocTypeCatalogue;
use corpus::DocTypeKey;
use serde::Serialize;

#[derive(Debug, Clone, Serialize, PartialEq, Eq)]
pub struct ViewLink {
    pub name: &'static str,
    pub href: String,
}

pub struct SetPresenters(BTreeMap<DocTypeKey, Vec<Arc<dyn SetPresenter>>>);

impl SetPresenters {
    /// Each presenter keyed by the set type its declaration is paired with,
    /// in name order; a presenter whose declaration the catalogue lacks is
    /// left out.
    #[must_use]
    pub fn of(
        presenters: Vec<Arc<dyn SetPresenter>>,
        catalogue: &DocTypeCatalogue,
    ) -> Self {
        let mut by_type: BTreeMap<DocTypeKey, Vec<Arc<dyn SetPresenter>>> =
            BTreeMap::new();
        for presenter in presenters {
            if let Some(kind) =
                catalogue.from_set_declaration(presenter.declaration())
            {
                by_type.entry(kind).or_default().push(presenter);
            } else {
                tracing::warn!(
                    view = presenter.name(),
                    "the set view's declaration is paired with no catalogued \
                     set type, so it is not served; return the very static \
                     the declarations crate registers, not a copy of it"
                );
            }
        }
        for presenters in by_type.values_mut() {
            presenters.sort_by_key(|presenter| presenter.name());
        }
        Self(by_type)
    }

    #[must_use]
    pub fn links_for(&self, kind: DocTypeKey, set_id: &str) -> Vec<ViewLink> {
        self.presenters_of(kind)
            .iter()
            .map(|presenter| ViewLink {
                name: presenter.name(),
                href: format!(
                    "/api/sets/{}/{}/views/{}",
                    kind.wire_token(),
                    path_segment(set_id),
                    presenter.name()
                ),
            })
            .collect()
    }

    #[must_use]
    pub fn presenter_for(
        &self,
        kind: DocTypeKey,
        name: &str,
    ) -> Option<Arc<dyn SetPresenter>> {
        self.presenters_of(kind)
            .iter()
            .find(|presenter| presenter.name() == name)
            .cloned()
    }

    fn presenters_of(&self, kind: DocTypeKey) -> &[Arc<dyn SetPresenter>] {
        self.0.get(&kind).map_or(&[], Vec::as_slice)
    }
}

/// `text` percent-encoded as one URL path segment: every byte but an
/// unreserved character is escaped, `/` included.
#[must_use]
pub fn path_segment(text: &str) -> String {
    text.bytes()
        .map(|byte| {
            if byte.is_ascii_alphanumeric() || b"-._~".contains(&byte) {
                char::from(byte).to_string()
            } else {
                format!("%{byte:02X}")
            }
        })
        .collect()
}

#[cfg(test)]
mod tests {
    use std::sync::Arc;

    use corpus::doc_type::{DocType, Listing};
    use corpus::set::page::{
        Bodies, PageHeader, SetPageDocument, SetPresenter, SetSnapshot,
    };
    use corpus::set::{Presentation, SetDeclaration, SetShape};
    use corpus::{DocTypeCatalogue, DocTypeKey};

    use super::{path_segment, SetPresenters, ViewLink};

    static ALBUMS: DocType = DocType {
        wire_token: "albums",
        listing: Listing::Set,
        ..DocType::FLAT_DEFAULTS
    };

    static SCRAPBOOKS: DocType = DocType {
        wire_token: "scrapbooks",
        listing: Listing::Set,
        ..DocType::FLAT_DEFAULTS
    };

    static ALBUM: SetDeclaration = SetDeclaration {
        shape: SetShape {
            root: "album.md",
            member_slots: &[],
        },
        presentation: Presentation::SetPage,
    };

    static SCRAPBOOK: SetDeclaration = SetDeclaration {
        shape: SetShape {
            root: "scrapbook.md",
            member_slots: &[],
        },
        presentation: Presentation::SetPage,
    };

    static UNCATALOGUED: SetDeclaration = SetDeclaration {
        shape: SetShape {
            root: "album.md",
            member_slots: &[],
        },
        presentation: Presentation::SetPage,
    };

    struct Presenter {
        name: &'static str,
        declaration: &'static SetDeclaration,
    }

    impl SetPresenter for Presenter {
        fn declaration(&self) -> &'static SetDeclaration {
            self.declaration
        }

        fn name(&self) -> &'static str {
            self.name
        }

        fn bodies_needed(&self, _set: &SetSnapshot) -> Vec<String> {
            Vec::new()
        }

        fn present(
            &self,
            set: &SetSnapshot,
            _bodies: &Bodies,
        ) -> SetPageDocument {
            SetPageDocument {
                header: PageHeader {
                    title: set.set_id.clone(),
                    marks: Vec::new(),
                    meta: None,
                },
                banner: None,
                default_member: None,
                sections: Vec::new(),
                members: Vec::new(),
            }
        }
    }

    fn albums() -> DocTypeKey {
        DocTypeKey::declared(&ALBUMS)
    }

    fn scrapbooks() -> DocTypeKey {
        DocTypeKey::declared(&SCRAPBOOKS)
    }

    fn presenter(
        name: &'static str,
        declaration: &'static SetDeclaration,
    ) -> Arc<dyn SetPresenter> {
        Arc::new(Presenter { name, declaration })
    }

    fn registry(presenters: Vec<Arc<dyn SetPresenter>>) -> SetPresenters {
        let catalogue = DocTypeCatalogue::new(
            &[albums(), scrapbooks()],
            &[(albums(), &ALBUM), (scrapbooks(), &SCRAPBOOK)],
        )
        .unwrap();
        SetPresenters::of(presenters, &catalogue)
    }

    fn link(name: &'static str, href: &str) -> ViewLink {
        ViewLink {
            name,
            href: href.to_owned(),
        }
    }

    #[test]
    fn a_set_type_with_a_registered_view_links_to_it() {
        let presenters = registry(vec![presenter("digest", &ALBUM)]);

        assert_eq!(
            presenters.links_for(albums(), "trip"),
            [link("digest", "/api/sets/albums/trip/views/digest")]
        );
    }

    #[test]
    fn a_set_type_without_a_view_links_to_none() {
        let presenters = registry(vec![presenter("digest", &ALBUM)]);

        assert_eq!(presenters.links_for(scrapbooks(), "trip"), []);
    }

    #[test]
    fn a_set_id_is_encoded_as_one_path_segment() {
        let presenters = registry(vec![presenter("digest", &ALBUM)]);

        assert_eq!(
            presenters.links_for(albums(), "odd name %41/é?#"),
            [link(
                "digest",
                "/api/sets/albums/odd%20name%20%2541%2F%C3%A9%3F%23/views/digest"
            )]
        );
        assert_eq!(path_segment("a-b_c.d~e"), "a-b_c.d~e");
    }

    #[test]
    fn links_are_ordered_by_name() {
        let presenters = registry(vec![
            presenter("zeta", &ALBUM),
            presenter("alpha", &ALBUM),
        ]);

        assert_eq!(
            presenters.links_for(albums(), "trip"),
            [
                link("alpha", "/api/sets/albums/trip/views/alpha"),
                link("zeta", "/api/sets/albums/trip/views/zeta"),
            ]
        );
    }

    #[test]
    fn a_view_is_found_by_its_set_type_and_name() {
        let presenters = registry(vec![
            presenter("digest", &ALBUM),
            presenter("cover", &SCRAPBOOK),
        ]);

        let found = |kind, name| {
            presenters
                .presenter_for(kind, name)
                .map(|presenter| (presenter.name(), presenter.declaration()))
        };
        assert!(found(albums(), "digest").is_some_and(
            |(name, declaration)| {
                name == "digest" && std::ptr::eq(declaration, &raw const ALBUM)
            }
        ));
        assert!(found(albums(), "cover").is_none());
        assert!(found(scrapbooks(), "digest").is_none());
    }

    #[test]
    fn a_presenter_whose_declaration_is_not_catalogued_is_left_out() {
        let presenters = registry(vec![
            presenter("stray", &UNCATALOGUED),
            presenter("digest", &ALBUM),
        ]);

        assert_eq!(
            presenters.links_for(albums(), "trip"),
            [link("digest", "/api/sets/albums/trip/views/digest")]
        );
        assert!(presenters.presenter_for(albums(), "stray").is_none());
    }
}
