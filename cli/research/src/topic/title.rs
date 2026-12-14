//! What a topic-research set is called on its page.

use crate::topic::lifecycle::Manifest;
use crate::topic::lifecycle::ManifestStanding;

#[must_use]
pub fn set_title(standing: &ManifestStanding, set_id: &str) -> String {
    match standing {
        ManifestStanding::Trusted(Manifest {
            title: Some(title), ..
        }) => title.clone(),
        ManifestStanding::Trusted(_) | ManifestStanding::Untrusted(_) => {
            set_id.to_owned()
        }
    }
}

#[cfg(test)]
mod tests {
    use super::set_title;
    use crate::topic::lifecycle::Manifest;
    use crate::topic::lifecycle::ManifestFault;
    use crate::topic::lifecycle::ManifestStanding;
    use crate::topic::lifecycle::SetStatus;

    fn trusted(title: Option<&str>) -> ManifestStanding {
        ManifestStanding::Trusted(Manifest {
            status: SetStatus::Outlined,
            reopened: false,
            round_count: 1,
            primary: None,
            title: title.map(str::to_owned),
        })
    }

    #[test]
    fn a_trusted_manifest_with_a_title_titles_the_set() {
        assert_eq!(
            set_title(&trusted(Some("Caching costs")), "caching"),
            "Caching costs"
        );
    }

    #[test]
    fn a_trusted_manifest_without_a_title_is_titled_by_the_set_id() {
        assert_eq!(set_title(&trusted(None), "caching"), "caching");
    }

    #[test]
    fn an_untrusted_manifest_is_titled_by_the_set_id_whatever_its_title() {
        for fault in [
            ManifestFault::Unparseable,
            ManifestFault::BadStatus(Some("drafted".to_owned())),
        ] {
            assert_eq!(
                set_title(
                    &ManifestStanding::Untrusted(fault.clone()),
                    "caching"
                ),
                "caching",
                "{fault:?}"
            );
        }
    }
}
