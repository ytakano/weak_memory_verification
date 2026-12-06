#![no_main]
use std::sync::atomic::{AtomicU32, Ordering::Relaxed};
const BOUND: usize = match option_env!("WMV_BOUND") {
    Some("3") => 3,
    _ => panic!("expected WMV_BOUND=3"),
};
#[no_mangle]
fn miri_start(_argc: isize, _argv: *const *const u8) -> isize {
    for _ in 0..BOUND {
        let x = AtomicU32::new(0);
        if x.compare_exchange_weak(0, 1, Relaxed, Relaxed) == Err(0) {
            std::process::abort();
        }
    }
    0
}
