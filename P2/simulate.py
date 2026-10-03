from __future__ import annotations

import argparse
import json
import math
import random
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"

TX_PATH = DATA / "transactions.jsonl"
LABEL_PATH = DATA / "labels.jsonl"
PROFILE_PATH = DATA / "profiles.json"
SCREENING_PATH = DATA / "screening.json"


@dataclass
class CustomerProfile:
    account_id: str
    home_country: str = "IN"
    mean_amount: float = 3500.0
    amount_std: float = 1800.0
    usual_channels: List[str] = field(default_factory=lambda: ["UPI", "CARD"])
    usual_devices: List[str] = field(default_factory=list)
    usual_beneficiaries: List[str] = field(default_factory=list)
    normal_hour_start: int = 7
    normal_hour_end: int = 23
    risk_tier: str = "LOW"


@dataclass
class Transaction:
    transaction_id: str
    timestamp: str
    sender_id: str
    receiver_id: str
    amount: float
    channel: str
    merchant_id: Optional[str]
    device_id: str
    ip: str
    country: str
    currency: str = "INR"
    direction: str = "OUT"
    auth_result: str = "SUCCESS"
    scenario: str = "NORMAL"


@dataclass
class DelayedLabel:
    transaction_id: str
    label: int
    source: str
    available_at: str
    note: str = ""


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def append_jsonl(path: Path, row: dict) -> None:
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, separators=(",", ":")) + "\n")
        f.flush()


def write_json(path: Path, obj) -> None:
    with path.open("w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2)


def random_ip(rng: random.Random) -> str:
    return f"{rng.randint(10,223)}.{rng.randint(0,255)}.{rng.randint(0,255)}.{rng.randint(1,254)}"


def normal_amount(rng: random.Random, mean: float, std: float) -> float:
    sigma = 0.55
    mu = math.log(max(mean, 1.0)) - 0.5 * sigma * sigma
    x = rng.lognormvariate(mu, sigma)
    return round(min(max(x, 50.0), max(mean + 4 * std, mean * 8)), 2)


def build_profiles(seed: int = 42) -> Dict[str, CustomerProfile]:
    rng = random.Random(seed)
    out: Dict[str, CustomerProfile] = {}

    for i in range(10):
        aid = f"A{100+i}"
        out[aid] = CustomerProfile(
            account_id=aid,
            mean_amount=rng.choice([1200, 1800, 2500, 3500, 5000, 8000, 12000]),
            amount_std=rng.choice([500, 800, 1200, 1800, 2500, 4000]),
            usual_channels=rng.sample(["UPI", "CARD", "IMPS", "NEFT"], 2),
            usual_devices=[f"D{100+i}", f"D{200+i}"],
            usual_beneficiaries=[f"B{500+i}", f"B{600+i}", f"B{700+i}"],
            risk_tier=rng.choice(["LOW", "LOW", "LOW", "MEDIUM"]),
        )
    return out


def build_screening() -> Dict[str, dict]:
    state = {
        f"A{100+i}": {"sanctioned": False, "blacklisted": False, "source": None}
        for i in range(10)
    }
    state.update(
        {
            "RISK001": {
                "sanctioned": False,
                "blacklisted": True,
                "source": "internal_watchlist",
            },
            "RISK002": {
                "sanctioned": False,
                "blacklisted": True,
                "source": "consortium_pattern_feed",
            },
            "SANC001": {
                "sanctioned": True,
                "blacklisted": False,
                "source": "synthetic_sanctions_feed",
            },
        }
    )
    return state


def bootstrap(seed: int = 42, reset: bool = False) -> Dict[str, CustomerProfile]:
    DATA.mkdir(exist_ok=True)

    profiles = build_profiles(seed)
    write_json(PROFILE_PATH, {k: asdict(v) for k, v in profiles.items()})
    write_json(SCREENING_PATH, build_screening())

    if reset:
        TX_PATH.write_text("", encoding="utf-8")
        LABEL_PATH.write_text("", encoding="utf-8")

    return profiles


class FraudStreamSimulator:
    """
    Produces normal traffic plus controlled fraud scenarios and delayed labels.
    """

    def __init__(
        self,
        profiles: Dict[str, CustomerProfile],
        seed: int = 42,
        start_time: Optional[datetime] = None,
    ) -> None:
        self.profiles = profiles
        self.rng = random.Random(seed)
        self.now = start_time or datetime.now(timezone.utc)

        # Preserve transaction-id monotonicity across simulator restarts when
        # --reset is not used. This prevents the engine's idempotency layer from
        # treating newly emitted transactions as duplicates.
        last_id = 0
        if TX_PATH.exists():
            for row in TX_PATH.read_text(encoding="utf-8").splitlines():
                if not row.strip():
                    continue
                try:
                    txid = str(json.loads(row).get("transaction_id", ""))
                    if txid.startswith("TX"):
                        last_id = max(last_id, int(txid[2:]))
                except (json.JSONDecodeError, ValueError):
                    continue
        self.tx_no = last_id + 1
        self.pending: List[DelayedLabel] = []

    def txid(self) -> str:
        value = f"TX{self.tx_no:08d}"
        self.tx_no += 1
        return value

    def advance(self, lo: int = 3, hi: int = 45) -> None:
        self.now += timedelta(seconds=self.rng.randint(lo, hi))

    def schedule_label(
        self,
        transaction_id: str,
        label: int,
        source: str,
        delay_seconds: int,
        note: str,
    ) -> None:
        self.pending.append(
            DelayedLabel(
                transaction_id=transaction_id,
                label=label,
                source=source,
                available_at=iso(self.now + timedelta(seconds=delay_seconds)),
                note=note,
            )
        )

    def normal(self) -> Transaction:
        sender = self.rng.choice(list(self.profiles))
        p = self.profiles[sender]
        channel = self.rng.choice(p.usual_channels)

        tx = Transaction(
            transaction_id=self.txid(),
            timestamp=iso(self.now),
            sender_id=sender,
            receiver_id=self.rng.choice(p.usual_beneficiaries),
            amount=normal_amount(self.rng, p.mean_amount, p.amount_std),
            channel=channel,
            merchant_id=(
                f"M{self.rng.randint(100,140)}"
                if channel == "CARD"
                else None
            ),
            device_id=self.rng.choice(p.usual_devices),
            ip=random_ip(self.rng),
            country=p.home_country,
            scenario="NORMAL",
        )
        self.schedule_label(
            tx.transaction_id,
            0,
            "settlement_or_analyst",
            self.rng.randint(30, 180),
            "Synthetic legitimate outcome",
        )
        return tx

    def huge_international(self) -> Transaction:
        sender = self.rng.choice(list(self.profiles))
        p = self.profiles[sender]

        tx = Transaction(
            transaction_id=self.txid(),
            timestamp=iso(self.now),
            sender_id=sender,
            receiver_id=f"NEW{self.rng.randint(8000,9999)}",
            amount=round(max(250000.0, p.mean_amount * self.rng.uniform(20, 80)), 2),
            channel="WIRE",
            merchant_id=None,
            device_id=f"NEWDEV{self.rng.randint(5000,9999)}",
            ip=random_ip(self.rng),
            country=self.rng.choice(["SG", "AE", "GB", "US"]),
            scenario="HUGE_INTERNATIONAL_NEW_DEVICE",
        )
        self.schedule_label(
            tx.transaction_id,
            1,
            "chargeback",
            self.rng.randint(45, 150),
            "Synthetic confirmed fraud",
        )
        return tx

    def velocity_burst(self) -> List[Transaction]:
        sender = self.rng.choice(list(self.profiles))
        p = self.profiles[sender]
        out = []

        for _ in range(self.rng.randint(6, 9)):
            tx = Transaction(
                transaction_id=self.txid(),
                timestamp=iso(self.now),
                sender_id=sender,
                receiver_id=f"BURST{self.rng.randint(1,4)}",
                amount=round(max(9000, p.mean_amount * self.rng.uniform(2.5, 6.0)), 2),
                channel="IMPS",
                merchant_id=None,
                device_id=self.rng.choice(p.usual_devices),
                ip=random_ip(self.rng),
                country="IN",
                scenario="VELOCITY_BURST",
            )
            out.append(tx)
            self.schedule_label(
                tx.transaction_id,
                1,
                "analyst_confirmation",
                self.rng.randint(40, 160),
                "Synthetic rapid-transfer fraud pattern",
            )
            self.now += timedelta(seconds=self.rng.randint(2, 7))
        return out

    def blacklist_hit(self) -> Transaction:
        sender = self.rng.choice(list(self.profiles))
        p = self.profiles[sender]

        tx = Transaction(
            transaction_id=self.txid(),
            timestamp=iso(self.now),
            sender_id=sender,
            receiver_id=self.rng.choice(["RISK001", "RISK002"]),
            amount=round(max(15000, p.mean_amount * self.rng.uniform(2, 8)), 2),
            channel=self.rng.choice(["IMPS", "NEFT", "WIRE"]),
            merchant_id=None,
            device_id=self.rng.choice(p.usual_devices),
            ip=random_ip(self.rng),
            country="IN",
            scenario="BLACKLISTED_COUNTERPARTY",
        )
        self.schedule_label(
            tx.transaction_id,
            1,
            "screening_confirmation",
            self.rng.randint(10, 50),
            "Synthetic blacklist-confirmed risky transfer",
        )
        return tx

    def sanctions_hit(self) -> Transaction:
        sender = self.rng.choice(list(self.profiles))
        p = self.profiles[sender]

        tx = Transaction(
            transaction_id=self.txid(),
            timestamp=iso(self.now),
            sender_id=sender,
            receiver_id="SANC001",
            amount=round(max(50000, p.mean_amount * self.rng.uniform(8, 15)), 2),
            channel="WIRE",
            merchant_id=None,
            device_id=self.rng.choice(p.usual_devices),
            ip=random_ip(self.rng),
            country="AE",
            scenario="SANCTIONS_HIT",
        )
        self.schedule_label(
            tx.transaction_id,
            1,
            "screening_confirmation",
            self.rng.randint(5, 20),
            "Synthetic sanctions match",
        )
        return tx

    def legit_novel_beneficiary(self) -> Transaction:
        sender = self.rng.choice(list(self.profiles))
        p = self.profiles[sender]

        tx = Transaction(
            transaction_id=self.txid(),
            timestamp=iso(self.now),
            sender_id=sender,
            receiver_id=f"LEGITNEW{self.rng.randint(1000,9999)}",
            amount=round(max(3000, p.mean_amount * self.rng.uniform(1.0, 2.5)), 2),
            channel=self.rng.choice(["UPI", "IMPS"]),
            merchant_id=None,
            device_id=self.rng.choice(p.usual_devices),
            ip=random_ip(self.rng),
            country="IN",
            scenario="NEW_BENEFICIARY_LEGIT",
        )
        self.schedule_label(
            tx.transaction_id,
            0,
            "analyst_confirmation",
            self.rng.randint(40, 120),
            "Synthetic legitimate novel-beneficiary transfer",
        )
        return tx

    def generate(self, fraud_rate: float = 0.12) -> List[Transaction]:
        if self.rng.random() >= fraud_rate:
            out = [self.normal()]
            self.advance()
            return out

        scenario = self.rng.choices(
            ["huge", "burst", "blacklist", "sanctions", "legit_novel"],
            weights=[0.30, 0.25, 0.20, 0.10, 0.15],
            k=1,
        )[0]

        if scenario == "huge":
            out = [self.huge_international()]
        elif scenario == "burst":
            out = self.velocity_burst()
        elif scenario == "blacklist":
            out = [self.blacklist_hit()]
        elif scenario == "sanctions":
            out = [self.sanctions_hit()]
        else:
            out = [self.legit_novel_beneficiary()]

        self.advance()
        return out

    def flush_due_labels(self, current_time: Optional[datetime] = None) -> int:
        current_time = current_time or self.now
        remaining = []
        written = 0

        for label in self.pending:
            available = datetime.fromisoformat(label.available_at.replace("Z", "+00:00"))
            if available <= current_time:
                append_jsonl(LABEL_PATH, asdict(label))
                written += 1
            else:
                remaining.append(label)

        self.pending = remaining
        return written


def generate_batch(
    count: int = 500,
    seed: int = 42,
    fraud_rate: float = 0.12,
    reset: bool = True,
) -> None:
    profiles = bootstrap(seed, reset)
    sim = FraudStreamSimulator(profiles, seed)

    emitted = 0
    emitted_ids = set()

    while emitted < count:
        for tx in sim.generate(fraud_rate):
            if emitted >= count:
                break
            append_jsonl(TX_PATH, asdict(tx))
            emitted_ids.add(tx.transaction_id)
            emitted += 1

    # A velocity-burst generator can create several transactions at once. If
    # the requested batch size cuts through that burst, discard labels for the
    # transactions that were never written to the transaction stream.
    sim.pending = [
        label for label in sim.pending
        if label.transaction_id in emitted_ids
    ]

    # Batch mode exposes all outcomes for offline training/testing.
    sim.flush_due_labels(sim.now + timedelta(days=1))

    print(f"Generated {emitted} transactions")
    print(f"Transactions : {TX_PATH}")
    print(f"Labels       : {LABEL_PATH}")
    print(f"Profiles     : {PROFILE_PATH}")
    print(f"Screening    : {SCREENING_PATH}")


def stream_forever(
    seed: int = 42,
    fraud_rate: float = 0.12,
    interval: float = 0.6,
    reset: bool = False,
) -> None:
    profiles = bootstrap(seed, reset)
    sim = FraudStreamSimulator(profiles, seed)

    print("Streaming synthetic fraud events. Ctrl+C to stop.")
    print(f"transactions -> {TX_PATH}")
    print(f"labels       -> {LABEL_PATH}")

    try:
        while True:
            for tx in sim.generate(fraud_rate):
                append_jsonl(TX_PATH, asdict(tx))
                print(
                    f"{tx.transaction_id} | "
                    f"{tx.sender_id}->{tx.receiver_id} | "
                    f"{tx.channel} | ₹{tx.amount:.2f} | "
                    f"{tx.country} | {tx.scenario}"
                )

            released = sim.flush_due_labels()
            if released:
                print(f"  released {released} delayed label(s)")

            time.sleep(max(0.0, interval))
    except KeyboardInterrupt:
        print("\nStopped simulator.")


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Synthetic transaction stream for the fraud MVP")
    p.add_argument("--mode", choices=["batch", "stream"], default="batch")
    p.add_argument("--count", type=int, default=500)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--fraud-rate", type=float, default=0.12)
    p.add_argument("--interval", type=float, default=0.6)
    p.add_argument("--reset", action="store_true")
    return p.parse_args()


if __name__ == "__main__":
    args = parse_args()

    if not 0.0 <= args.fraud_rate <= 1.0:
        raise SystemExit("--fraud-rate must be between 0 and 1")

    if args.mode == "batch":
        generate_batch(
            count=args.count,
            seed=args.seed,
            fraud_rate=args.fraud_rate,
            reset=True,
        )
    else:
        stream_forever(
            seed=args.seed,
            fraud_rate=args.fraud_rate,
            interval=args.interval,
            reset=args.reset,
        )
