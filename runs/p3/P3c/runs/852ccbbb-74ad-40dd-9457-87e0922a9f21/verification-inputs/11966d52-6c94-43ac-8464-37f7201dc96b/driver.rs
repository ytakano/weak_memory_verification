mod model;
fn main() {
    let bound: usize = std::env::var("WMV_BOUND").unwrap().parse().unwrap();
    let mut builder = loom::model::Builder::new();
    builder.max_threads = 5;
    builder.max_branches = 1000;
    builder.checkpoint_interval = 20000;
    builder.check(move || model::check(bound));
    eprintln!("WMV_LOOM_DRIVER_RETURNED");
}
