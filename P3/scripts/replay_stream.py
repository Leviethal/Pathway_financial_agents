"""Replay a generated CSV through the same live Pathway pipeline."""

import argparse
import os


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", nargs="?", default="data/streams/transactions")
    args = parser.parse_args()
    os.environ["TRANSACTION_SOURCE"] = args.path
    from src.pipeline import main as run_pipeline
    run_pipeline()


if __name__=="__main__":
    main()
