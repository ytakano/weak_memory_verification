#![cfg_attr(p0_miri, no_main)]

#[cfg(feature = "loom")]
use loom::{cell::UnsafeCell, sync::atomic};
#[cfg(not(feature = "loom"))]
use std::{cell::UnsafeCell, sync::atomic};

use atomic::{fence, AtomicU32, Ordering::*};

struct State {
    x: AtomicU32,
    y: AtomicU32,
    payload: UnsafeCell<u32>,
}

// The only non-atomic accesses are in MM12. The writer stores 1 to y with
// Release after writing the payload. The reader accesses payload only after
// reading 1 from y with Acquire. There is one writer and one reader.
unsafe impl Sync for State {}

impl State {
    fn new() -> Self {
        Self {
            x: AtomicU32::new(0),
            y: AtomicU32::new(0),
            payload: UnsafeCell::new(0),
        }
    }

    fn write_payload(&self) {
        #[cfg(feature = "loom")]
        self.payload.with_mut(|ptr| unsafe { *ptr = 1 });
        #[cfg(not(feature = "loom"))]
        unsafe {
            *self.payload.get() = 1
        };
    }

    fn read_payload(&self) -> u32 {
        #[cfg(feature = "loom")]
        return self.payload.with(|ptr| unsafe { *ptr });
        #[cfg(not(feature = "loom"))]
        unsafe {
            *self.payload.get()
        }
    }
}

type Worker = fn(&State) -> u32;

#[cfg(feature = "loom")]
fn parallel<const N: usize>(workers: [Worker; N]) -> [u32; N] {
    use loom::{sync::Arc, thread};
    let state = Arc::new(State::new());
    let mut references = workers.map(|_| Arc::clone(&state)).into_iter();
    workers
        .map(|worker| {
            let state = references.next().unwrap();
            thread::spawn(move || worker(&state))
        })
        .map(|handle| handle.join().unwrap())
}

#[cfg(not(any(feature = "loom", p0_miri)))]
fn parallel<const N: usize>(workers: [Worker; N]) -> [u32; N] {
    let state = State::new();
    let state = &state;
    std::thread::scope(|scope| {
        workers
            .map(|worker| scope.spawn(move || worker(state)))
            .map(|handle| handle.join().unwrap())
    })
}

#[cfg(p0_miri)]
fn parallel<const N: usize>(workers: [Worker; N]) -> [u32; N] {
    use std::{ffi::c_void, ptr};

    // The public Miri probe uses its Linux x86-64 pthread shims. Each worker
    // receives its own slot; the parent reads it only after joining the worker.
    struct Task<'a> {
        state: &'a State,
        run: Worker,
        result: u32,
    }
    extern "C" {
        fn pthread_create(
            thread: *mut u64,
            attr: *const c_void,
            start: extern "C" fn(*mut c_void) -> *mut c_void,
            arg: *mut c_void,
        ) -> i32;
        fn pthread_join(thread: u64, result: *mut *mut c_void) -> i32;
    }
    extern "C" fn start(arg: *mut c_void) -> *mut c_void {
        let task = unsafe { &mut *arg.cast::<Task<'_>>() };
        task.result = (task.run)(task.state);
        ptr::null_mut()
    }

    let state = State::new();
    let mut tasks = workers.map(|run| Task {
        state: &state,
        run,
        result: 0,
    });
    let mut threads = [0; N];
    for i in 0..N {
        let arg = ptr::addr_of_mut!(tasks[i]).cast();
        if unsafe { pthread_create(&mut threads[i], ptr::null(), start, arg) } != 0 {
            std::process::abort();
        }
    }
    for thread in threads {
        if unsafe { pthread_join(thread, ptr::null_mut()) } != 0 {
            std::process::abort();
        }
    }
    tasks.map(|task| task.result)
}

fn publish<const CASE: u32>(state: &State) -> u32 {
    if CASE == 12 {
        state.write_payload();
    } else {
        state.x.store(1, Relaxed);
    }
    if CASE == 7 {
        fence(Release);
    }
    let order = if CASE == 1 || CASE == 7 {
        Relaxed
    } else {
        Release
    };
    state.y.store(1, order);
    0
}

fn observe<const CASE: u32>(state: &State) -> u32 {
    let active = match CASE {
        1 => state.y.load(Relaxed) == 1,
        6 => state.y.load(Acquire) == 2,
        7 => {
            let flag = state.y.load(Relaxed);
            fence(Acquire);
            flag == 1
        }
        9 => state.y.compare_exchange(1, 2, Acquire, Relaxed) == Ok(1),
        10 => state.y.compare_exchange(2, 3, AcqRel, Acquire) == Err(1),
        _ => state.y.load(Acquire) == 1,
    };
    if !active {
        return 0;
    }
    let data = if CASE == 12 {
        state.read_payload()
    } else {
        state.x.load(Relaxed)
    };
    if data == 0 {
        1
    } else {
        2
    }
}

fn extend(state: &State) -> u32 {
    let _ = state.y.compare_exchange(1, 2, Relaxed, Relaxed);
    0
}

fn exchange_pattern<const CASE: u32>(store: &AtomicU32, load: &AtomicU32) -> u32 {
    let order = if CASE == 81 { SeqCst } else { Relaxed };
    if CASE == 3 {
        let value = load.load(order);
        store.store(1, order);
        return value;
    }
    store.store(1, order);
    if CASE == 82 {
        fence(SeqCst);
    }
    load.load(order)
}

fn buffering<const CASE: u32>() -> bool {
    let [left, right] = parallel([
        |s| exchange_pattern::<CASE>(&s.x, &s.y),
        |s| exchange_pattern::<CASE>(&s.y, &s.x),
    ]);
    let expected = u32::from(CASE == 3);
    left == expected && right == expected
}

fn iriw() -> bool {
    let [_, _, left, right] = parallel([
        |s| {
            s.x.store(1, Relaxed);
            0
        },
        |s| {
            s.y.store(1, Relaxed);
            0
        },
        |s| {
            let first = s.x.load(Relaxed);
            let second = s.y.load(Relaxed);
            u32::from(first == 1 && second == 0)
        },
        |s| {
            let first = s.y.load(Relaxed);
            let second = s.x.load(Relaxed);
            u32::from(first == 1 && second == 0)
        },
    ]);
    left == 1 && right == 1
}

fn publication<const CASE: u32>(active: bool) -> bool {
    let result = if CASE == 6 {
        parallel([publish::<CASE>, observe::<CASE>, extend])[1]
    } else {
        parallel([publish::<CASE>, observe::<CASE>])[1]
    };
    result == if active { 2 } else { 1 }
}

fn outcome(case: u32, active: bool) -> bool {
    match case {
        1 => publication::<1>(active),
        2 => buffering::<2>(),
        3 => buffering::<3>(),
        4 => iriw(),
        5 => publication::<5>(active),
        6 => publication::<6>(active),
        7 => publication::<7>(active),
        81 => buffering::<81>(),
        82 => buffering::<82>(),
        9 => publication::<9>(active),
        10 => publication::<10>(active),
        11 => State::new().x.compare_exchange_weak(0, 1, Relaxed, Relaxed) == Err(0),
        12 => publication::<12>(active),
        _ => unreachable!(),
    }
}

#[cfg(feature = "loom")]
fn main() {
    let mut args = std::env::args().skip(1);
    let case = args
        .next()
        .expect("case number")
        .parse()
        .expect("valid number");
    let active = match args.next().as_deref() {
        None => false,
        Some("active") => true,
        _ => panic!("invalid probe"),
    };
    tracing_subscriber::fmt()
        .without_time()
        .with_ansi(false)
        .with_env_filter("loom::model=info")
        .init();
    let builder = loom::model::Builder::new();
    println!("{builder:?}");
    builder.check(move || assert!(!outcome(case, active), "Public outcome reached"));
}

#[cfg(not(feature = "loom"))]
const CASE: u32 = {
    let digits = env!("P0_MM_CASE").as_bytes();
    let mut value = 0;
    let mut i = 0;
    while i < digits.len() {
        value = value * 10 + (digits[i] - b'0') as u32;
        i += 1;
    }
    value
};

#[cfg(not(feature = "loom"))]
const PROBE_ACTIVE: bool = option_env!("P0_MM_ACTIVE").is_some();

#[cfg(p0_miri)]
#[no_mangle]
fn miri_start(_argc: isize, _argv: *const *const u8) -> isize {
    if outcome(CASE, PROBE_ACTIVE) {
        std::process::abort();
    }
    0
}

#[cfg(not(any(feature = "loom", p0_miri)))]
fn main() {
    assert!(!outcome(CASE, PROBE_ACTIVE), "Public outcome reached");
}
