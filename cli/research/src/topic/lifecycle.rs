//! The statuses a set moves through, from `brief` to `finalise`, and
//! whether its manifest can be trusted to say which one it is in.

use crate::topic::layout::SYNTHESIS;
use crate::topic::member::Frontmatter;
use crate::topic::member::Member;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum SetStatus {
    Briefed,
    Outlined,
    Researching,
    Synthesised,
    Complete,
}

impl SetStatus {
    pub const ALL: [Self; 5] = [
        Self::Briefed,
        Self::Outlined,
        Self::Researching,
        Self::Synthesised,
        Self::Complete,
    ];

    #[must_use]
    pub const fn name(self) -> &'static str {
        match self {
            Self::Briefed => "briefed",
            Self::Outlined => "outlined",
            Self::Researching => "researching",
            Self::Synthesised => "synthesised",
            Self::Complete => "complete",
        }
    }

    #[must_use]
    pub fn named(name: &str) -> Option<Self> {
        Self::ALL.into_iter().find(|status| status.name() == name)
    }

    #[must_use]
    pub const fn is_consultable(self) -> bool {
        matches!(self, Self::Synthesised | Self::Complete)
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ManifestStanding {
    Trusted(Manifest),
    Untrusted(ManifestFault),
}

impl ManifestStanding {
    #[must_use]
    pub fn read(manifest: &Member) -> Self {
        let fields = match &manifest.frontmatter {
            Frontmatter::Parsed(fields) => fields,
            Frontmatter::Malformed => {
                return Self::Untrusted(ManifestFault::Unparseable);
            }
            Frontmatter::Absent => {
                return Self::Untrusted(ManifestFault::BadStatus(None));
            }
        };
        let Some(status) = fields.status.as_deref().and_then(SetStatus::named)
        else {
            return Self::Untrusted(ManifestFault::BadStatus(
                fields.status.clone(),
            ));
        };
        Self::Trusted(Manifest {
            status,
            reopened: is_reopened(status, fields.primary.as_deref()),
            round_count: fields.round_count.or_zero(),
            primary: fields.primary.clone(),
            title: fields.title.clone(),
        })
    }

    #[must_use]
    pub const fn name(&self) -> &'static str {
        match self {
            Self::Trusted(_) => "trusted",
            Self::Untrusted(_) => "untrusted",
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Manifest {
    pub status: SetStatus,
    pub reopened: bool,
    pub round_count: u32,
    pub primary: Option<String>,
    pub title: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ManifestFault {
    Unparseable,
    BadStatus(Option<String>),
}

impl ManifestFault {
    #[must_use]
    pub const fn name(&self) -> &'static str {
        match self {
            Self::Unparseable => "unparseable",
            Self::BadStatus(_) => "bad-status",
        }
    }

    #[must_use]
    pub fn recorded_status(&self) -> Option<&str> {
        match self {
            Self::Unparseable => None,
            Self::BadStatus(recorded) => recorded.as_deref(),
        }
    }
}

#[must_use]
pub fn is_reopened(status: SetStatus, primary: Option<&str>) -> bool {
    status == SetStatus::Researching && primary == Some(SYNTHESIS)
}

#[cfg(test)]
mod tests {
    use super::SetStatus;

    #[test]
    fn only_a_synthesised_or_complete_set_is_consultable() {
        let consultable: Vec<&str> = SetStatus::ALL
            .into_iter()
            .filter(|status| status.is_consultable())
            .map(SetStatus::name)
            .collect();
        assert_eq!(consultable, ["synthesised", "complete"]);
    }

    #[test]
    fn the_declared_status_ramp_is_every_status_in_order() {
        let names: Vec<&str> = SetStatus::ALL.map(SetStatus::name).to_vec();
        let ramp = research_declarations::topic::SET
            .status_ramp
            .map(corpus::set::StatusRamp::statuses);
        assert_eq!(ramp, Some(names.as_slice()));
    }

    #[test]
    fn the_declared_status_ramp_is_the_manifests_status_vocabulary() {
        let vocab = corpus::frontmatter_validation::schema::row_for(
            "topic-research",
            "manifest",
        )
        .map(|row| row.status_vocab);
        let ramp = research_declarations::topic::SET
            .status_ramp
            .map(corpus::set::StatusRamp::statuses);
        assert_eq!(ramp, vocab);
    }

    #[test]
    fn a_status_is_named_as_the_manifest_records_it() {
        for status in SetStatus::ALL {
            assert_eq!(SetStatus::named(status.name()), Some(status));
        }
        assert_eq!(SetStatus::named("drafted"), None);
    }

    use super::is_reopened;
    use super::Manifest;
    use super::ManifestFault;
    use super::ManifestStanding;
    use crate::topic::counts::StoredCount;
    use crate::topic::member::Fields;
    use crate::topic::member::Frontmatter;
    use crate::topic::member::Member;

    fn manifest_with(frontmatter: Frontmatter) -> Member {
        Member {
            path: "manifest.md".to_owned(),
            frontmatter,
        }
    }

    fn manifest_of(fields: Fields) -> Member {
        manifest_with(Frontmatter::Parsed(Box::new(fields)))
    }

    fn recording(status: &str, primary: Option<&str>) -> Member {
        manifest_of(Fields {
            status: Some(status.to_owned()),
            primary: primary.map(str::to_owned),
            round_count: StoredCount::Count(2),
            ..Fields::default()
        })
    }

    fn reopened(standing: &ManifestStanding) -> Option<bool> {
        match standing {
            ManifestStanding::Trusted(manifest) => Some(manifest.reopened),
            ManifestStanding::Untrusted(_) => None,
        }
    }

    #[test]
    fn a_researching_set_whose_primary_is_the_synthesis_is_reopened() {
        let standing = ManifestStanding::read(&recording(
            "researching",
            Some("synthesis.md"),
        ));

        assert!(is_reopened(SetStatus::Researching, Some("synthesis.md")));
        assert_eq!(
            standing,
            ManifestStanding::Trusted(Manifest {
                status: SetStatus::Researching,
                reopened: true,
                round_count: 2,
                primary: Some("synthesis.md".to_owned()),
                title: None,
            })
        );
    }

    #[test]
    fn a_researching_set_whose_primary_is_the_brief_is_not_reopened() {
        let standing =
            ManifestStanding::read(&recording("researching", Some("brief.md")));

        assert!(!is_reopened(SetStatus::Researching, Some("brief.md")));
        assert!(!is_reopened(SetStatus::Researching, None));
        assert_eq!(reopened(&standing), Some(false));
    }

    #[test]
    fn a_synthesised_or_complete_set_is_never_reopened() {
        for status in [SetStatus::Synthesised, SetStatus::Complete] {
            let standing = ManifestStanding::read(&recording(
                status.name(),
                Some("synthesis.md"),
            ));

            assert!(!is_reopened(status, Some("synthesis.md")), "{status:?}");
            assert_eq!(reopened(&standing), Some(false), "{status:?}");
        }
    }

    #[test]
    fn a_manifest_with_unparseable_frontmatter_is_untrusted() {
        let standing =
            ManifestStanding::read(&manifest_with(Frontmatter::Malformed));

        assert_eq!(
            standing,
            ManifestStanding::Untrusted(ManifestFault::Unparseable)
        );
    }

    #[test]
    fn a_manifest_with_no_frontmatter_is_untrusted_naming_no_status() {
        let standing =
            ManifestStanding::read(&manifest_with(Frontmatter::Absent));

        assert_eq!(
            standing,
            ManifestStanding::Untrusted(ManifestFault::BadStatus(None))
        );
    }

    #[test]
    fn a_manifest_naming_a_status_outside_the_five_is_untrusted_naming_it() {
        let standing = ManifestStanding::read(&recording("drafted", None));

        assert_eq!(
            standing,
            ManifestStanding::Untrusted(ManifestFault::BadStatus(Some(
                "drafted".to_owned()
            )))
        );
    }

    #[test]
    fn a_manifest_naming_no_status_is_untrusted() {
        let standing = ManifestStanding::read(&manifest_of(Fields {
            round_count: StoredCount::Count(2),
            ..Fields::default()
        }));

        assert_eq!(
            standing,
            ManifestStanding::Untrusted(ManifestFault::BadStatus(None))
        );
    }

    #[test]
    fn a_trusted_manifest_reads_an_unreadable_or_missing_round_count_as_zero() {
        for round_count in [
            StoredCount::Missing,
            StoredCount::Unreadable("two".to_owned()),
        ] {
            let standing = ManifestStanding::read(&manifest_of(Fields {
                status: Some("outlined".to_owned()),
                round_count: round_count.clone(),
                ..Fields::default()
            }));

            assert_eq!(
                standing,
                ManifestStanding::Trusted(Manifest {
                    status: SetStatus::Outlined,
                    reopened: false,
                    round_count: 0,
                    primary: None,
                    title: None,
                }),
                "{round_count:?}"
            );
        }
    }

    #[test]
    fn a_trusted_manifest_carries_its_primary() {
        let standing = ManifestStanding::read(&recording(
            "synthesised",
            Some("synthesis.md"),
        ));

        let primary = match standing {
            ManifestStanding::Trusted(manifest) => manifest.primary,
            ManifestStanding::Untrusted(_) => None,
        };
        assert_eq!(primary.as_deref(), Some("synthesis.md"));
    }

    #[test]
    fn a_trusted_manifest_carries_its_title() {
        let standing = ManifestStanding::read(&manifest_of(Fields {
            status: Some("briefed".to_owned()),
            title: Some("Caching costs".to_owned()),
            ..Fields::default()
        }));

        let title = match standing {
            ManifestStanding::Trusted(manifest) => manifest.title,
            ManifestStanding::Untrusted(_) => None,
        };
        assert_eq!(title.as_deref(), Some("Caching costs"));
    }

    #[test]
    fn each_standing_and_fault_has_its_name() {
        let trusted = ManifestStanding::read(&recording("briefed", None));
        let unparseable = ManifestFault::Unparseable;
        let bad_status = ManifestFault::BadStatus(Some("drafted".to_owned()));

        assert_eq!(trusted.name(), "trusted");
        assert_eq!(
            ManifestStanding::Untrusted(unparseable.clone()).name(),
            "untrusted"
        );
        assert_eq!(unparseable.name(), "unparseable");
        assert_eq!(bad_status.name(), "bad-status");
        assert_eq!(unparseable.recorded_status(), None);
        assert_eq!(bad_status.recorded_status(), Some("drafted"));
        assert_eq!(ManifestFault::BadStatus(None).recorded_status(), None);
    }
}
