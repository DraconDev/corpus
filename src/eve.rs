// Keep the `cargo r` compatibility binary on its own target path so Cargo
// does not warn about the same source file being used twice.
include!("main.rs");
