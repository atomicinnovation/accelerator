//! The HTTP client the workspace's crates build theirs from, so that one place
//! decides how a client looks up a host.
//!
//! A caller still names the roots its client trusts and sets its own deadlines
//! and redirect policy.

#![deny(unsafe_code)]
#![deny(clippy::undocumented_unsafe_blocks)]

pub mod blocking;
mod system_resolver;

use std::ops::Deref;

use reqwest::ClientBuilder;

/// A client to convert from what [`Client::builder`] built, which nothing
/// checks.
///
/// It has no `Default`, because reqwest's would skip the shared builder.
#[derive(Debug, Clone)]
pub struct Client(reqwest::Client);

impl Client {
    pub fn builder() -> ClientBuilder {
        ClientBuilder::new()
    }
}

impl From<reqwest::Client> for Client {
    fn from(client: reqwest::Client) -> Self {
        Self(client)
    }
}

impl Deref for Client {
    type Target = reqwest::Client;

    fn deref(&self) -> &Self::Target {
        &self.0
    }
}
