test_loopback_seam::declare!("CANARY");

#[allow(
    clippy::missing_const_for_fn,
    reason = "a binary's main cannot be const"
)]
fn main() {
    test_loopback_seam::keep_marker!();
}
