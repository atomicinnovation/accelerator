//! The blocking counterpart of [`crate::Client`].

use std::ops::Deref;

use reqwest::blocking::ClientBuilder;

/// A blocking client to convert from what [`Client::builder`] built, which
/// nothing checks.
///
/// It has no `Default`, because reqwest's would skip the shared builder.
#[derive(Debug, Clone)]
pub struct Client(reqwest::blocking::Client);

impl Client {
    pub fn builder() -> ClientBuilder {
        crate::Client::builder().into()
    }
}

impl From<reqwest::blocking::Client> for Client {
    fn from(client: reqwest::blocking::Client) -> Self {
        Self(client)
    }
}

impl Deref for Client {
    type Target = reqwest::blocking::Client;

    fn deref(&self) -> &Self::Target {
        &self.0
    }
}
