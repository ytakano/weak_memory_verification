#![no_main]
use std::sync::atomic::{AtomicU32, Ordering};
const BOUND: &str = match option_env!("WMV_BOUND") {
    Some(value) => value,
    None => panic!("WMV_BOUND is required"),
};
#[no_mangle]
fn miri_start(_argc: isize, _argv: *const *const u8) -> isize {
    if BOUND.as_bytes() != b"3" { std::process::abort(); }
    let slot = AtomicU32::new(1);
    if slot.compare_exchange_weak(1, 2, Ordering::AcqRel, Ordering::Acquire) == Err(1) {
        std::process::abort();
    }
    0
}