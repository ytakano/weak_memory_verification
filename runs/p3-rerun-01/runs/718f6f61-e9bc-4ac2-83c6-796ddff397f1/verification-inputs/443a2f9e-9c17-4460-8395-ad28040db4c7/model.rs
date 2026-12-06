#![no_main]
use std::sync::atomic::{AtomicU32, Ordering::Relaxed};
const BOUND: usize = match option_env!("WMV_BOUND") {
    Some(digits) => {
        let digits = digits.as_bytes();
        assert!(digits.len() == 1);
        assert!(digits[0] == b'3');
        (digits[0] - b'0') as usize
    }
    None => panic!("expected WMV_BOUND=3"),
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
