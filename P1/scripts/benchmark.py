"""Measure live-path throughput and latency on the local machine."""
import argparse
import json
import os
import sys
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import psutil

from app.ingestion.simulator import MarketSimulator
from app.models.model_loader import load_runtime
from app.streaming.pipeline import PipelineService


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--events", type=int, default=10000)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    if args.events < 1:
        parser.error("--events must be positive")
    runtime = load_runtime()
    service = PipelineService(runtime)
    simulator = MarketSimulator(seed=args.seed)
    process = psutil.Process(os.getpid())
    cpu_start = process.cpu_times()
    wall_start = perf_counter()
    for event in simulator.events(args.events):
        service.process_market(event)
    elapsed = perf_counter() - wall_start
    cpu_end = process.cpu_times()
    cpu_seconds = (cpu_end.user + cpu_end.system) - (cpu_start.user + cpu_start.system)
    result = {
        "events_processed": args.events,
        "elapsed_seconds": elapsed,
        "throughput_events_per_second": args.events / elapsed if elapsed else 0,
        "latency_ms": service.latency.snapshot(),
        "component_latency_ms": {
            "features": service.feature_latency.snapshot(),
            "inference": service.inference_latency.snapshot(),
            "risk": service.risk_latency.snapshot(),
        },
        "cpu_seconds": cpu_seconds,
        "cpu_percent_one_core": 100 * cpu_seconds / elapsed if elapsed else 0,
        "rss_mb": process.memory_info().rss / (1024 * 1024),
        "model_version": runtime.version,
        "model_validation_metrics": runtime.metrics,
    }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
