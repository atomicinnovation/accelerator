//! The Linear provider client: credential resolution, a bounded transport over
//! the single GraphQL endpoint, and the body-parsing classification that turns
//! a wire outcome into the port's `TrackerError`.
//!
//! No ADF layer: Linear is Markdown-native. A description is sent escaped for
//! Linear's parser and read back as stored.

pub mod attach;
pub mod auth;
pub mod body_dialect;
pub mod cache;
pub mod catalogue;
pub mod classify;
pub mod client;
pub mod comment;
pub mod description;
pub mod discovery;
pub mod error;
pub mod failure;
pub mod filter;
pub mod healing;
pub mod resolution;
pub mod storage_limit;
pub mod surface;
pub mod transition;
pub mod transport;
pub mod update;
pub mod upload;

pub use crate::auth::resolve_credentials;
pub use crate::auth::Credentials;
pub use crate::body_dialect::LinearBodyDialect;
pub use crate::classify::classify;
pub use crate::classify::GraphQlError;
pub use crate::classify::Operation;
pub use crate::classify::Outcome;
pub use crate::client::DetailedPage;
pub use crate::client::LinearClient;
pub use crate::description::Description;
pub use crate::error::ClientError;
pub use crate::failure::LinearFailure;
pub use crate::surface::SurfaceError;
pub use crate::transition::StateId;
pub use crate::transport::Received;
pub use crate::transport::Transport;
pub use crate::update::UpdateFields;
pub use crate::upload::EchoedHeader;
pub use crate::upload::UploadTransport;
