//! The member a topic-research set opens on.

use crate::topic::layout::BRIEF;
use crate::topic::lifecycle::ManifestStanding;
use crate::topic::member::Member;

#[must_use]
pub fn opening_member(
    standing: &ManifestStanding,
    members: &[Member],
    root_path: &str,
) -> Option<String> {
    let is_member = |path: &str| {
        path == root_path || members.iter().any(|m| m.path == path)
    };
    let brief = is_member(BRIEF).then(|| BRIEF.to_owned());
    match standing {
        ManifestStanding::Untrusted(_) => brief,
        ManifestStanding::Trusted(manifest) => manifest
            .primary
            .clone()
            .filter(|primary| is_member(primary))
            .or(brief)
            .or_else(|| Some(root_path.to_owned())),
    }
}

#[cfg(test)]
mod tests {
    use super::opening_member;
    use crate::topic::lifecycle::Manifest;
    use crate::topic::lifecycle::ManifestFault;
    use crate::topic::lifecycle::ManifestStanding;
    use crate::topic::lifecycle::SetStatus;
    use crate::topic::member::Fields;
    use crate::topic::member::Frontmatter;
    use crate::topic::member::Member;

    const ROOT: &str = "manifest.md";

    fn trusted(primary: Option<&str>) -> ManifestStanding {
        ManifestStanding::Trusted(Manifest {
            status: SetStatus::Synthesised,
            reopened: false,
            round_count: 1,
            primary: primary.map(str::to_owned),
            title: None,
        })
    }

    fn untrusted() -> ManifestStanding {
        ManifestStanding::Untrusted(ManifestFault::Unparseable)
    }

    fn members(paths: &[&str]) -> Vec<Member> {
        paths
            .iter()
            .map(|path| Member {
                path: (*path).to_owned(),
                frontmatter: Frontmatter::Parsed(Box::default()),
            })
            .collect()
    }

    fn unrecognised_brief() -> Vec<Member> {
        vec![Member {
            path: "brief.md".to_owned(),
            frontmatter: Frontmatter::Parsed(Box::new(Fields {
                kind: Some("report".to_owned()),
                ..Fields::default()
            })),
        }]
    }

    #[test]
    fn a_set_opens_on_the_member_its_primary_names() {
        let set = members(&["brief.md", "synthesis.md"]);

        assert_eq!(
            opening_member(&trusted(Some("synthesis.md")), &set, ROOT)
                .as_deref(),
            Some("synthesis.md")
        );
        assert_eq!(
            opening_member(&trusted(Some("brief.md")), &set, ROOT).as_deref(),
            Some("brief.md")
        );
    }

    #[test]
    fn a_primary_naming_no_member_or_no_primary_opens_on_the_brief() {
        let set = members(&["brief.md"]);

        for primary in [Some("synthesis.md"), None] {
            assert_eq!(
                opening_member(&trusted(primary), &set, ROOT).as_deref(),
                Some("brief.md"),
                "{primary:?}"
            );
        }
    }

    #[test]
    fn with_no_usable_primary_and_no_brief_the_set_opens_on_the_manifest() {
        let set = members(&["outline.md"]);

        for primary in [Some("synthesis.md"), None] {
            assert_eq!(
                opening_member(&trusted(primary), &set, ROOT).as_deref(),
                Some(ROOT),
                "{primary:?}"
            );
        }
    }

    #[test]
    fn a_primary_naming_the_manifest_opens_on_the_manifest() {
        let set = members(&["brief.md"]);

        assert_eq!(
            opening_member(&trusted(Some(ROOT)), &set, ROOT).as_deref(),
            Some(ROOT)
        );
    }

    #[test]
    fn an_untrusted_manifest_opens_on_the_brief_whatever_its_primary() {
        let set = members(&["brief.md", "synthesis.md"]);

        assert_eq!(
            opening_member(&untrusted(), &set, ROOT).as_deref(),
            Some("brief.md")
        );
    }

    #[test]
    fn an_untrusted_manifest_without_a_brief_opens_on_no_member() {
        let set = members(&["synthesis.md"]);

        assert_eq!(opening_member(&untrusted(), &set, ROOT), None);
    }

    #[test]
    fn an_unrecognised_brief_md_is_still_opened_on() {
        let set = unrecognised_brief();

        for standing in [trusted(None), untrusted()] {
            assert_eq!(
                opening_member(&standing, &set, ROOT).as_deref(),
                Some("brief.md"),
                "{standing:?}"
            );
        }
    }
}
