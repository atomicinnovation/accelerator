//! The configuration domain core: value objects, ports, the precedence
//! resolution and nested-path walk, the recognised-key catalogue, and the pure
//! legacy-layout predicate.
//!
//! Depends on no infrastructure — no serde, YAML, or filesystem crate enters
//! its closure. Those concerns live in the `config-adapters` crate.

pub mod catalogue;
pub mod consent;
pub mod credentials;
pub mod error;
pub mod identifier;
pub mod key;
pub mod legacy;
pub mod legacy_alias;
pub mod level;
pub mod node;
pub mod open_setting;
pub mod paths;
pub mod precedence;
pub mod provenance;
pub mod render;
pub mod service;
pub mod template;
pub mod tracker_block;

pub use crate::error::ConfigError;
pub use crate::error::Existing;
pub use crate::identifier::validate_identifier;
pub use crate::key::Key;
pub use crate::legacy_alias::emit_deprecation_once;
pub use crate::legacy_alias::resolve_with_deprecated_fallback;
pub use crate::legacy_alias::AliasedScalar;
pub use crate::legacy_alias::REMOVAL_RELEASE;
pub use crate::level::Level;
pub use crate::node::Mapping;
pub use crate::node::Node;
pub use crate::node::Scalar;
pub use crate::precedence::env_beats_config;
pub use crate::render::render_value;
pub use crate::service::project;
pub use crate::service::ConfigAccess;
pub use crate::service::ConfigService;
pub use crate::service::CustomLens;
pub use crate::service::EjectOutcome;
pub use crate::service::EjectResult;
pub use crate::service::LensFields;
pub use crate::service::PersonalFile;
pub use crate::service::ReadConfigLevel;
pub use crate::service::ReadContent;
pub use crate::service::ReadLensCatalogue;
pub use crate::service::ReadTemplate;
pub use crate::service::Resolution;
pub use crate::service::Resolved;
pub use crate::service::ResolvedTemplate;
pub use crate::service::Scaffold;
pub use crate::service::Source;
pub use crate::service::TemplateFallback;
pub use crate::service::TemplateOverride;
pub use crate::service::TemplateSource;
pub use crate::service::Value;
pub use crate::service::WriteConfigLevel;
