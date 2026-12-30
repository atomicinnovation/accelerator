//! The check boxes of a document under `meta/`.

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum BoxState {
    Ticked,
    Unticked,
}
