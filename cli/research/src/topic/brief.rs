//! The source profiles a set's brief lists, which decide whether a pair
//! nothing yet answers is still to be researched or skipped.

use crate::topic::member::Member;
use crate::topic::outline::DEFAULT_PROFILE;

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct BriefProfiles(Vec<String>);

impl BriefProfiles {
    /// The profiles the recognised brief lists, or only the default profile
    /// when there is no such brief or it names no `source_profiles`.
    #[must_use]
    pub fn read(recognised_brief: Option<&Member>) -> Self {
        Self(
            recognised_brief
                .and_then(Member::fields)
                .and_then(|fields| fields.source_profiles.clone())
                .unwrap_or_else(|| vec![DEFAULT_PROFILE.to_owned()]),
        )
    }

    #[must_use]
    pub fn lists(&self, profile: &str) -> bool {
        self.0.iter().any(|listed| listed == profile)
    }

    #[must_use]
    pub fn profiles(&self) -> &[String] {
        &self.0
    }
}

#[cfg(test)]
mod tests {
    use super::BriefProfiles;
    use crate::topic::member::Fields;
    use crate::topic::member::Frontmatter;
    use crate::topic::member::Member;

    fn brief(frontmatter: Frontmatter) -> Member {
        Member {
            path: "brief.md".to_owned(),
            frontmatter,
        }
    }

    fn listing(profiles: Option<&[&str]>) -> Member {
        brief(Frontmatter::Parsed(Box::new(Fields {
            kind: Some("brief".to_owned()),
            source_profiles: profiles.map(|profiles| {
                profiles.iter().map(|&profile| profile.to_owned()).collect()
            }),
            ..Fields::default()
        })))
    }

    #[test]
    fn a_brief_naming_no_profiles_lists_only_the_default_profile() {
        let unlisting = listing(None);
        let malformed = brief(Frontmatter::Malformed);
        let bare = brief(Frontmatter::Absent);

        for brief in [None, Some(&unlisting), Some(&malformed), Some(&bare)] {
            let profiles = BriefProfiles::read(brief);

            assert_eq!(profiles.profiles(), ["web"], "{brief:?}");
            assert!(profiles.lists("web"), "{brief:?}");
            assert!(!profiles.lists("openalex"), "{brief:?}");
        }
    }

    #[test]
    fn an_empty_profile_list_lists_no_profile() {
        let profiles = BriefProfiles::read(Some(&listing(Some(&[]))));

        assert!(profiles.profiles().is_empty());
        assert!(!profiles.lists("web"));
    }

    #[test]
    fn a_listed_profile_is_listed() {
        let profiles =
            BriefProfiles::read(Some(&listing(Some(&["openalex", "arxiv"]))));

        assert_eq!(profiles.profiles(), ["openalex", "arxiv"]);
        assert!(profiles.lists("openalex"));
        assert!(profiles.lists("arxiv"));
        assert!(!profiles.lists("web"));
        assert!(!profiles.lists("OpenAlex"));
    }
}
