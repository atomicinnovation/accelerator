//! Which Crossref pool a DOI call uses, decided by `crossref.mailto`.
//!
//! An implausible value calls anonymously rather than trying a lower rung:
//! the highest non-blank rung is the address the user chose, and falling
//! through would send another one, such as the team's, in its place. A blank
//! value is how a rung defers. A config file that cannot be read fails the
//! call, as it fails every other setting.

use std::fmt;

use config::credentials::Environment;
use config::open_setting::open_value;
use config::open_setting::OpenKey;
use config::open_setting::SettingSource;
use config::open_setting::UnreadableLevel;
use config::ConfigAccess;
use research::sources::crossref::ContactAddress;
use research::sources::service::CrossrefPool;

const KEY: &str = "crossref.mailto";

#[derive(Debug)]
pub enum CrossrefContact {
    Polite(ContactAddress),
    Anonymous,
    Implausible(ImplausibleContact),
}

#[derive(Debug)]
pub struct ImplausibleContact {
    value: String,
    source: SettingSource,
}

#[derive(Debug)]
pub struct UnreadableContact(UnreadableLevel);

impl CrossrefContact {
    /// # Errors
    ///
    /// [`UnreadableContact`] when a config file the ladder reaches cannot be
    /// read.
    pub fn resolved(
        environment: &dyn Environment,
        config: &dyn ConfigAccess,
    ) -> Result<Self, UnreadableContact> {
        let Some(setting) = open_value(environment, config, &contact_key())
            .map_err(UnreadableContact)?
        else {
            return Ok(Self::Anonymous);
        };
        Ok(match ContactAddress::parse(&setting.value) {
            Ok(Some(address)) => Self::Polite(address),
            Ok(None) => Self::Anonymous,
            Err(_) => Self::Implausible(ImplausibleContact {
                value: setting.value,
                source: setting.source,
            }),
        })
    }

    pub const fn pool(&self) -> CrossrefPool {
        match self {
            Self::Polite(_) => CrossrefPool::Polite,
            Self::Anonymous | Self::Implausible(_) => CrossrefPool::Public,
        }
    }

    pub const fn address(&self) -> Option<&ContactAddress> {
        match self {
            Self::Polite(address) => Some(address),
            Self::Anonymous | Self::Implausible(_) => None,
        }
    }

    pub const fn warning(&self) -> Option<&ImplausibleContact> {
        match self {
            Self::Implausible(implausible) => Some(implausible),
            Self::Polite(_) | Self::Anonymous => None,
        }
    }
}

#[allow(clippy::expect_used)]
fn contact_key() -> OpenKey {
    OpenKey::declared(KEY).expect("crossref.mailto is a declared open setting")
}

impl fmt::Display for ImplausibleContact {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(
            formatter,
            "warning: {KEY} from {} ({}) is not a plausible address; calling \
             Crossref anonymously without checking lower-precedence \
             settings; correct or unset it (a blank value falls through to \
             the next setting)",
            self.source,
            quoted(&self.value)
        )
    }
}

impl fmt::Display for UnreadableContact {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        let UnreadableLevel { level, reason } = &self.0;
        let file = SettingSource::Level(*level);
        write!(
            formatter,
            "research fetch: {KEY} could not be read from {file} ({reason}); \
             fix or remove {file}"
        )
    }
}

const QUOTED_CHARACTERS: usize = 80;

/// The value as configured, in visible ASCII alone so it can neither steer a
/// terminal nor hide or reorder text, and cut short so a long one cannot
/// flood the summary it is repeated into. A plausible address loses nothing.
fn quoted(value: &str) -> String {
    let shown = value
        .chars()
        .take(QUOTED_CHARACTERS)
        .map(visible)
        .collect::<String>();
    let length = value.chars().count();
    if length > QUOTED_CHARACTERS {
        format!("'{shown}...', {length} characters")
    } else {
        format!("'{shown}'")
    }
}

fn visible(character: char) -> String {
    if character.is_ascii_graphic() || character == ' ' {
        character.to_string()
    } else {
        character.escape_unicode().to_string()
    }
}

#[cfg(test)]
#[allow(clippy::expect_used, clippy::panic)]
mod tests {
    use config::credentials::Environment;
    use config::ConfigAccess;
    use config::ConfigError;
    use config::Key;
    use config::Level;
    use config::PersonalFile;
    use config::Resolved;
    use config::Scalar;
    use config::Value;
    use research::sources::service::CrossrefPool;

    use super::CrossrefContact;

    const VARIABLE: &str = "ACCELERATOR_CROSSREF_MAILTO";

    #[derive(Default)]
    struct Project {
        environment: Option<String>,
        personal: Option<String>,
        personal_unreadable: bool,
        team: Option<String>,
    }

    impl Environment for Project {
        fn read(&self, name: &str) -> Option<String> {
            (name == VARIABLE)
                .then(|| self.environment.clone())
                .flatten()
        }
    }

    impl ConfigAccess for Project {
        fn get(
            &self,
            key: &Key,
            level: Option<Level>,
        ) -> Result<Resolved, ConfigError> {
            assert_eq!(key.to_string(), "crossref.mailto");
            let value = match level {
                Some(Level::Personal) if self.personal_unreadable => {
                    return Err(ConfigError::Io {
                        path: Level::Personal.filename().to_owned(),
                        detail: "permission denied".to_owned(),
                    })
                }
                Some(Level::Personal) => &self.personal,
                Some(Level::Team) => &self.team,
                None => panic!("the ladder always names a level"),
            };
            Ok(value.as_ref().map_or(Resolved::Absent, |value| {
                Resolved::Found(Value::Scalar(Scalar::String(value.clone())))
            }))
        }

        fn set(
            &self,
            _key: &Key,
            _value: &str,
            _level: Level,
        ) -> Result<(), ConfigError> {
            panic!("resolving a contact never writes")
        }

        fn personal_file(&self) -> &PersonalFile {
            &PersonalFile::Readable
        }
    }

    fn resolved(project: &Project) -> CrossrefContact {
        CrossrefContact::resolved(project, project).expect("a readable ladder")
    }

    #[test]
    fn a_plausible_address_selects_the_polite_pool() {
        let contact = resolved(&Project {
            team: Some(" research@example.org ".to_owned()),
            ..Project::default()
        });

        let CrossrefContact::Polite(address) = &contact else {
            panic!("{contact:?} is not polite");
        };
        assert_eq!(address.as_str(), "research@example.org");
        assert_eq!(contact.pool(), CrossrefPool::Polite);
        assert!(contact.warning().is_none());
    }

    #[test]
    fn no_address_anywhere_calls_anonymously_without_a_warning() {
        let contact = resolved(&Project::default());

        assert!(matches!(contact, CrossrefContact::Anonymous));
        assert_eq!(contact.pool(), CrossrefPool::Public);
        assert!(contact.warning().is_none());
        assert!(contact.address().is_none());
    }

    #[test]
    fn an_implausible_address_calls_anonymously_without_falling_through() {
        let contact = resolved(&Project {
            environment: Some("not-an-address".to_owned()),
            team: Some("research@example.org".to_owned()),
            ..Project::default()
        });

        assert_eq!(contact.pool(), CrossrefPool::Public);
        assert!(contact.address().is_none());
        assert!(contact
            .warning()
            .is_some_and(|warning| warning.to_string().contains(VARIABLE)));
    }

    #[test]
    fn an_unreadable_level_is_an_error_even_with_a_lower_address() {
        let unreadable = CrossrefContact::resolved(
            &Project {
                personal_unreadable: true,
                team: Some("research@example.org".to_owned()),
                ..Project::default()
            },
            &Project {
                personal_unreadable: true,
                team: Some("research@example.org".to_owned()),
                ..Project::default()
            },
        );

        assert!(unreadable.is_err());
    }

    #[test]
    fn an_implausible_warning_names_its_source_and_value() {
        for (project, source) in [
            (
                Project {
                    environment: Some("a@b".to_owned()),
                    ..Project::default()
                },
                VARIABLE,
            ),
            (
                Project {
                    personal: Some("a@b".to_owned()),
                    ..Project::default()
                },
                "config.local.md",
            ),
            (
                Project {
                    team: Some("a@b".to_owned()),
                    ..Project::default()
                },
                "config.md",
            ),
        ] {
            let contact = resolved(&project);

            assert_eq!(
                contact.warning().map(ToString::to_string),
                Some(format!(
                    "warning: crossref.mailto from {source} ('a@b') is not a \
                     plausible address; calling Crossref anonymously without \
                     checking lower-precedence settings; correct or unset it \
                     (a blank value falls through to the next setting)"
                ))
            );
        }
    }

    #[test]
    fn an_implausible_warning_shows_control_characters_escaped() {
        let contact = resolved(&Project {
            environment: Some("a\u{1b}[2Jb@example.org".to_owned()),
            ..Project::default()
        });

        let warning = contact.warning().expect("a warning").to_string();

        assert!(!warning.contains('\u{1b}'), "{warning:?}");
        assert!(
            warning.contains(r"('a\u{1b}[2Jb@example.org')"),
            "{warning:?}"
        );
    }

    #[test]
    fn an_implausible_warning_shows_every_character_beyond_visible_ascii_escaped(
    ) {
        let contact = resolved(&Project {
            environment: Some(
                "a\u{202e}gro.elpmaxe\u{200b}@b\u{e9}".to_owned(),
            ),
            ..Project::default()
        });

        let warning = contact.warning().expect("a warning").to_string();

        assert!(
            warning
                .chars()
                .all(|character| character.is_ascii_graphic()
                    || character == ' '),
            "{warning:?}"
        );
        assert!(
            warning.contains(r"('a\u{202e}gro.elpmaxe\u{200b}@b\u{e9}')"),
            "{warning:?}"
        );
    }

    #[test]
    fn an_implausible_warning_quotes_at_most_eighty_characters_and_the_length()
    {
        let contact = resolved(&Project {
            environment: Some("x".repeat(500)),
            ..Project::default()
        });

        let warning = contact.warning().expect("a warning").to_string();

        assert!(
            warning.contains(&format!(
                "('{}...', 500 characters)",
                "x".repeat(80)
            )),
            "{warning:?}"
        );
        assert!(!warning.contains(&"x".repeat(81)), "{warning:?}");
    }

    #[test]
    fn an_unreadable_level_names_the_file_and_its_reason() {
        let project = Project {
            personal_unreadable: true,
            ..Project::default()
        };

        let unreadable = CrossrefContact::resolved(&project, &project)
            .expect_err("an unreadable level");

        assert_eq!(
            unreadable.to_string(),
            "research fetch: crossref.mailto could not be read from \
             config.local.md (I/O error on '.accelerator/config.local.md': \
             permission denied); fix or remove config.local.md"
        );
    }
}
