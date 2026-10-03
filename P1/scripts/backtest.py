"""Run a reproducible chronological backtest and report predictive accuracy."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.backtesting.runner import run_backtest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--events", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    if args.events < 10:
        parser.error("--events must be at least 10")
    print(json.dumps(run_backtest(args.events, args.seed), indent=2))


if __name__ == "__main__":
    main()
