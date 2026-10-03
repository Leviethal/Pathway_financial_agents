"""Generate a deterministic CSV replay stream with normal and risky events."""

import argparse
import csv
from datetime import datetime, timezone
from pathlib import Path


FIELDS = ["transaction_id", "event_time_ms", "sender_account_id", "receiver_account_id",
          "amount", "currency", "transaction_type", "channel", "merchant_id",
          "sender_country", "receiver_country", "device_id", "ip_address", "is_fraud"]


def transaction_row(i, base):
    fraud = i % 37 == 0 or i % 53 == 0 or i % 71 == 0
    amount = 75000.0 + i % 10000 if i % 37 == 0 else float(100 + (i * 137) % 5000)
    countries = ("IN", "US", "GB", "SG", "AE")
    return {
        "transaction_id": f"TX_{i:010d}", "event_time_ms": base + i * 1000,
        "sender_account_id": f"ACC_{i % 500:05d}",
        "receiver_account_id": f"ACC_{(i * 17 + 31) % 500:05d}",
        "amount": amount, "currency": "INR",
        "transaction_type": ("payment", "transfer", "withdrawal", "deposit")[i % 4],
        "channel": ("card", "upi", "bank_transfer", "crypto")[i % 4],
        "merchant_id": f"MER_{(i * 3) % 100:04d}",
        "sender_country": countries[i % len(countries)],
        "receiver_country": "AE" if i % 29 == 0 else countries[(i + 1) % len(countries)],
        "device_id": "DEV_SHARED_0001" if i % 23 == 0 else f"DEV_{(i * 5) % 100:04d}",
        "ip_address": "10.0.0.99" if i % 17 == 0 else f"10.0.{i % 20}.{(i * 7) % 250}",
        "is_fraud": str(fraud).lower(),
    }


def generate(path="data/streams/transactions", rows=1000):
    output_dir = Path(path)
    output_dir.mkdir(parents=True, exist_ok=True)
    batch_index = 0
    while (output_dir / f"transactions_{batch_index:03d}.csv").exists():
        batch_index += 1
    output = output_dir / f"transactions_{batch_index:03d}.csv"
    base = int(datetime.now(timezone.utc).timestamp() * 1000)
    with output.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        for i in range(rows):
            writer.writerow(transaction_row(i, base))
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="data/streams/transactions")
    parser.add_argument("--rows", type=int, default=1000)
    args = parser.parse_args()
    print(generate(args.output, args.rows))


if __name__=="__main__":
    main()
