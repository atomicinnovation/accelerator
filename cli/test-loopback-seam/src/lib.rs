#[macro_export]
macro_rules! declare {
    ($binary:literal) => {
        #[cfg(all(feature = "test-loopback", not(debug_assertions)))]
        compile_error!(
            "test-loopback must never be enabled in a release build"
        );

        #[cfg(feature = "test-loopback")]
        const TEST_LOOPBACK_MARKER: &str =
            concat!("ACCELERATOR_", $binary, "_TEST_LOOPBACK_MARKER");
    };
}

/// A release build that turns debug assertions back on slips past the guard
/// `declare!` emits, so the marker is read: stripping and LTO then keep its
/// bytes in the binary, where a scan can find them.
#[macro_export]
macro_rules! keep_marker {
    () => {
        #[cfg(feature = "test-loopback")]
        std::hint::black_box(TEST_LOOPBACK_MARKER);
    };
}
