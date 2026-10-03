"""Run the API's built-in simulation against a running local server."""
import argparse
import json
import time

import httpx


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--events", type=int, default=500)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--realtime", action="store_true")
    args = parser.parse_args()
    with httpx.Client(base_url=args.base_url, timeout=10) as client:
        before = client.get("/metrics").raise_for_status().json().get("market_events", 0)
        response = client.post("/simulate", json={"events": args.events, "seed": args.seed,
                                                   "realtime": args.realtime})
        response.raise_for_status()
        print("Simulation started:", json.dumps(response.json()))
        while True:
            metrics = client.get("/metrics").raise_for_status().json()
            if metrics.get("market_events", 0) - before >= args.events:
                break
            time.sleep(0.5)
        print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
