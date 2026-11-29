//! Synthetic computation benchmark only, not Windows or Remote Play latency.
use rewire_core::aim::{Aim, AimSettings};
use std::hint::black_box;
use std::time::{Duration, Instant};

fn main() {
    let mut aim = Aim::default();
    let settings = AimSettings::default();
    let mut durations = Vec::with_capacity(100_000);
    for i in 0..100_000 {
        let dx = i % 17 - 8;
        let dy = i % 13 - 6;
        let start = Instant::now();
        let at = Duration::from_millis(i as u64 * 4);
        aim.feed(at, black_box(dx), black_box(dy), settings);
        black_box(aim.tick(at, settings));
        durations.push(start.elapsed().as_nanos());
    }
    durations.sort_unstable();
    let percentile = |percent: usize| durations[(durations.len() - 1) * percent / 100];
    println!("Synthetic aim feed+tick (100000 samples; nanoseconds)");
    println!(
        "p50 {} | p95 {} | p99 {} | max {}",
        percentile(50),
        percentile(95),
        percentile(99),
        durations.last().unwrap_or(&0)
    );
}
