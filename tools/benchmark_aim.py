"""Measure local aim calculation cost using synthetic mouse reports, not gameplay latency."""
import argparse
import math
from statistics import median
from time import perf_counter

from rewire_core.aim import Aim
from rewire_core.domain.settings import AimSettings


def run(samples, sensitivity):
    aim = Aim()
    settings = AimSettings(sensitivity=sensitivity)
    durations = []
    for i in range(samples):
        now = 1.0 + i * 0.001
        aim.feed(now, math.sin(i / 40) * 3, math.cos(i / 40) * 2)
        start = perf_counter()
        aim.step(now, 0.001, settings)
        durations.append((perf_counter() - start) * 1000)
    durations.sort()
    print(f"Samples: {samples}; median {median(durations):.4f} ms; "
          f"p95 {durations[int(0.95 * (samples - 1))]:.4f} ms; max {durations[-1]:.4f} ms")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=int, default=10000)
    parser.add_argument("--sensitivity", type=float, default=11)
    args = parser.parse_args()
    if args.samples < 1:
        parser.error("samples must be positive")
    run(args.samples, args.sensitivity)


if __name__ == "__main__":
    main()
