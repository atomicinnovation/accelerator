//! The configuration error taxonomy and its boundary mapping.

use std::fmt::Display;
use std::fmt::Formatter;

use crate::key::Key;
use crate::level::Level;
use crate::paths::DocTypeDir;

/// What a conflicting segment already holds, from the perspective of the write
/// that was blocked.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Existing {
    Value,
    Section,
}

impl Existing {
    const fn opposite(self) -> &'static str {
        match self {
            Self::Value => "section",
            Self::Section => "value",
        }
    }
}

impl Display for Existing {
    fn fmt(&self, formatter: &mut Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::Value => write!(formatter, "value"),
            Self::Section => write!(formatter, "section"),
        }
    }
}

/// A configuration operation failure.
#[non_exhaustive]
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ConfigError {
    NotFound {
        key: Key,
        level: Option<Level>,
    },
    PathConflict {
        key: Key,
        at: String,
        existing: Existing,
    },
    MalformedFrontmatter {
        path: String,
        detail: String,
    },
    Io {
        path: String,
        detail: String,
    },
    InvalidKey {
        key: String,
    },
    Invalid {
        detail: String,
    },
    InsecurePersonalFile {
        path: String,
        mode: u32,
    },
    UnsafePath {
        path: String,
    },
    LegacyLayout,
    PluginRootUnavailable,
    PluginRootNotAnInstallation {
        path: String,
    },
    OverlappingDocRoots {
        container: Box<DocTypeDir>,
        contained: Box<DocTypeDir>,
    },
}

impl ConfigError {
    /// Whether `--fail-safe` must not absorb this failure.
    ///
    /// Exhaustive inside the defining crate, so a new variant does not compile
    /// until it is classified — `#[non_exhaustive]` would otherwise let a
    /// caller's wildcard default it to degradable.
    #[must_use]
    pub const fn is_refusal(&self) -> bool {
        match self {
            Self::Invalid { .. }
            | Self::InsecurePersonalFile { .. }
            | Self::PluginRootUnavailable
            | Self::PluginRootNotAnInstallation { .. }
            | Self::OverlappingDocRoots { .. } => true,
            Self::NotFound { .. }
            | Self::PathConflict { .. }
            | Self::MalformedFrontmatter { .. }
            | Self::Io { .. }
            | Self::InvalidKey { .. }
            | Self::UnsafePath { .. }
            | Self::LegacyLayout => false,
        }
    }
}

impl Display for ConfigError {
    fn fmt(&self, formatter: &mut Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::NotFound { key, level: None } => {
                write!(formatter, "config key '{key}' is not set")
            }
            Self::NotFound {
                key,
                level: Some(level),
            } => write!(
                formatter,
                "config key '{key}' is not set at level '{level}'"
            ),
            Self::PathConflict { key, at, existing } => write!(
                formatter,
                "cannot set '{key}': '{at}' is a {existing}, not a {}",
                existing.opposite()
            ),
            Self::MalformedFrontmatter { path, detail } => write!(
                formatter,
                "config file '{path}' has malformed frontmatter: {detail}"
            ),
            Self::Io { path, detail } => {
                write!(formatter, "I/O error on '{path}': {detail}")
            }
            Self::InvalidKey { key } => write!(
                formatter,
                "invalid config key '{key}': expected dot-separated \
                 non-empty segments"
            ),
            Self::Invalid { detail } => write!(formatter, "{detail}"),
            Self::InsecurePersonalFile { path, mode } => write!(
                formatter,
                "E_LOCAL_PERMS_INSECURE: {path} is mode {mode:04o} or a \
                 symlink; run 'chmod 600 {path}' to use it"
            ),
            Self::UnsafePath { path } => write!(
                formatter,
                "refusing to follow an unsafe config path '{path}'"
            ),
            Self::LegacyLayout => write!(
                formatter,
                "Accelerator: legacy config detected at \
                 .claude/accelerator.md.\n\
                 Run /accelerator:migrate to update the layout, then retry."
            ),
            Self::PluginRootUnavailable => write!(
                formatter,
                "the plugin installation root is unknown: set \
                 ACCELERATOR_PLUGIN_ROOT, or invoke accelerator through \
                 bin/accelerator, which derives it"
            ),
            Self::PluginRootNotAnInstallation { path } => write!(
                formatter,
                "the plugin root '{path}' is not an Accelerator \
                 installation (no templates/ directory); check \
                 ACCELERATOR_PLUGIN_ROOT"
            ),
            Self::OverlappingDocRoots {
                container,
                contained,
            } => write!(
                formatter,
                "paths.{} ({}) overlaps paths.{} ({}); doc roots may not \
                 equal or contain one another. Move one of them out of the \
                 other, e.g. `accelerator config set paths.{} <dir>`",
                container.path_key,
                container.dir,
                contained.path_key,
                contained.dir,
                container.path_key
            ),
        }
    }
}

impl std::error::Error for ConfigError {}

impl From<ConfigError> for kernel::Error {
    fn from(error: ConfigError) -> Self {
        Self::Failed(error.to_string())
    }
}

#[cfg(test)]
mod tests {
    use super::{ConfigError, Existing};
    use crate::key::Key;
    use crate::level::Level;

    #[test]
    fn not_found_names_the_key() -> Result<(), ConfigError> {
        let error = ConfigError::NotFound {
            key: Key::parse("core.example")?,
            level: None,
        };
        assert_eq!(error.to_string(), "config key 'core.example' is not set");
        Ok(())
    }

    #[test]
    fn level_scoped_not_found_names_the_level() -> Result<(), ConfigError> {
        let error = ConfigError::NotFound {
            key: Key::parse("core.example")?,
            level: Some(Level::Team),
        };
        assert_eq!(
            error.to_string(),
            "config key 'core.example' is not set at level 'team'"
        );
        Ok(())
    }

    #[test]
    fn descent_conflict_reads_value_not_section() -> Result<(), ConfigError> {
        let error = ConfigError::PathConflict {
            key: Key::parse("core.example")?,
            at: "core".to_owned(),
            existing: Existing::Value,
        };
        assert_eq!(
            error.to_string(),
            "cannot set 'core.example': 'core' is a value, not a section"
        );
        Ok(())
    }

    #[test]
    fn container_conflict_reads_section_not_value() -> Result<(), ConfigError> {
        let error = ConfigError::PathConflict {
            key: Key::parse("net")?,
            at: "net".to_owned(),
            existing: Existing::Section,
        };
        assert_eq!(
            error.to_string(),
            "cannot set 'net': 'net' is a section, not a value"
        );
        Ok(())
    }

    #[test]
    fn malformed_frontmatter_names_the_path_and_detail() {
        let error = ConfigError::MalformedFrontmatter {
            path: ".accelerator/config.local.md".to_owned(),
            detail: "line 3, column 1: did not find expected key".to_owned(),
        };
        assert_eq!(
            error.to_string(),
            "config file '.accelerator/config.local.md' has malformed \
             frontmatter: line 3, column 1: did not find expected key"
        );
    }

    #[test]
    fn io_names_the_path_and_detail() {
        let error = ConfigError::Io {
            path: ".accelerator/config.md".to_owned(),
            detail: "permission denied".to_owned(),
        };
        assert_eq!(
            error.to_string(),
            "I/O error on '.accelerator/config.md': permission denied"
        );
    }

    #[test]
    fn invalid_key_names_the_offending_key() {
        let error = ConfigError::InvalidKey { key: String::new() };
        assert_eq!(
            error.to_string(),
            "invalid config key '': expected dot-separated non-empty segments"
        );
    }

    #[test]
    fn legacy_layout_names_the_migrate_directive() {
        let rendered = ConfigError::LegacyLayout.to_string();
        assert!(rendered.contains(".claude/accelerator.md"));
        assert!(rendered.contains("/accelerator:migrate"));
        assert_eq!(rendered.lines().count(), 2);
    }

    #[test]
    fn plugin_root_unavailable_names_the_variable_and_the_bootstrap() {
        let rendered = ConfigError::PluginRootUnavailable.to_string();
        assert!(rendered.contains("ACCELERATOR_PLUGIN_ROOT"));
        assert!(rendered.contains("bin/accelerator"));
    }

    #[test]
    fn plugin_root_not_an_installation_names_the_path_and_variable() {
        let rendered = ConfigError::PluginRootNotAnInstallation {
            path: "/tmp/not-a-plugin".to_owned(),
        }
        .to_string();
        assert!(rendered.contains("/tmp/not-a-plugin"));
        assert!(rendered.contains("ACCELERATOR_PLUGIN_ROOT"));
        assert!(!rendered.contains("unknown"));
    }

    #[test]
    fn a_missing_plugin_root_is_a_refusal_and_a_read_failure_is_not() {
        assert!(ConfigError::PluginRootUnavailable.is_refusal());
        assert!(ConfigError::PluginRootNotAnInstallation {
            path: "/tmp/not-a-plugin".to_owned(),
        }
        .is_refusal());
        assert!(!ConfigError::LegacyLayout.is_refusal());
        assert!(!ConfigError::Io {
            path: ".accelerator/config.md".to_owned(),
            detail: "permission denied".to_owned(),
        }
        .is_refusal());
        assert!(ConfigError::Invalid {
            detail: "bad".to_owned()
        }
        .is_refusal());
        assert!(ConfigError::InsecurePersonalFile {
            path: ".accelerator/config.local.md".to_owned(),
            mode: 0o644,
        }
        .is_refusal());
    }

    #[test]
    fn maps_into_the_kernel_boundary_error() -> Result<(), ConfigError> {
        let error = ConfigError::NotFound {
            key: Key::parse("core.example")?,
            level: None,
        };
        let boundary: kernel::Error = error.into();
        assert_eq!(
            boundary.to_string(),
            "config key 'core.example' is not set"
        );
        Ok(())
    }
}
