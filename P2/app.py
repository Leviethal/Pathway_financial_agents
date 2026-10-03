from __future__ import annotations

"""
Minimal end-to-end fraud engine.

Architecture implemented:
    transaction stream
        -> enrichment + streaming state
        -> features
        -> screening + deterministic rules
        -> Half-Space Trees + LightGBM
        -> risk fusion
        -> machine-only action
        -> delayed ground-truth feedback
        -> online update / periodic LightGBM retrain

The default "local" runner is intentionally dependency-light and easy to debug.
The optional "pathway" runner uses Pathway's streaming JSONL connector as the
ingestion/output engine while reusing exactly the same FraudEngine.

Run:
    python app.py --mode batch
    python app.py --mode stream
    python app.py --mode pathway
"""

import argparse
import json
import math
import os
import statistics
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Deque, Dict, Iterable, List, Mapping, Optional, Set, Tuple

from models import FraudModels


ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
STATE_DIR = ROOT / "state"

TX_PATH = DATA_DIR / "transactions.jsonl"
LABEL_PATH = DATA_DIR / "labels.jsonl"
PROFILES_PATH = DATA_DIR / "profiles.json"
SCREENING_PATH = DATA_DIR / "screening.json"

DECISIONS_PATH = STATE_DIR / "decisions.jsonl"
PREDICTIONS_PATH = STATE_DIR / "predictions.jsonl"
LABELED_PATH = STATE_DIR / "labeled_examples.jsonl"
METRICS_PATH = STATE_DIR / "metrics.json"
PATHWAY_OUTPUT_PATH = STATE_DIR / "pathway_decisions.jsonl"
PATHWAY_FEEDBACK_PATH = STATE_DIR / "pathway_feedback.jsonl"
CASE_QUEUE_PATH = STATE_DIR / "case_queue.jsonl"


# ---------------------------------------------------------------------------
# General helpers
# ---------------------------------------------------------------------------

def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def parse_ts(value: str) -> float:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()


def append_jsonl(path: Path, row: Mapping) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(dict(row), separators=(",", ":"), default=str) + "\n")
        f.flush()


def read_json(path: Path, default):
    if not path.exists():
        return default
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def iter_jsonl(path: Path) -> Iterable[dict]:
    if not path.exists():
        return
    with path.open("r", encoding="utf-8") as f:
        for raw in f:
            raw = raw.strip()
            if not raw:
                continue
            try:
                yield json.loads(raw)
            except json.JSONDecodeError:
                # Streaming writers can briefly expose a partial final line.
                continue


def clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, float(x)))


def safe_log1p(x: float) -> float:
    return math.log1p(max(0.0, float(x)))


def finite(x, default: float = 0.0) -> float:
    try:
        x = float(x)
    except (TypeError, ValueError):
        return default
    return x if math.isfinite(x) else default


# ---------------------------------------------------------------------------
# Streaming account state
# ---------------------------------------------------------------------------

@dataclass
class RunningStats:
    n: int = 0
    mean: float = 0.0
    m2: float = 0.0

    def update(self, x: float) -> None:
        x = float(x)
        self.n += 1
        delta = x - self.mean
        self.mean += delta / self.n
        delta2 = x - self.mean
        self.m2 += delta * delta2

    @property
    def variance(self) -> float:
        if self.n < 2:
            return 0.0
        return self.m2 / (self.n - 1)

    @property
    def std(self) -> float:
        return math.sqrt(max(self.variance, 0.0))


@dataclass
class Activity:
    ts: float
    amount: float
    direction: str  # OUT / IN


@dataclass
class AccountState:
    account_id: str
    home_country: str = "IN"

    amount_stats: RunningStats = field(default_factory=RunningStats)
    recent: Deque[Activity] = field(default_factory=deque)

    known_devices: Set[str] = field(default_factory=set)
    known_countries: Set[str] = field(default_factory=set)
    known_beneficiaries: Set[str] = field(default_factory=set)

    last_tx_ts: Optional[float] = None
    last_country: Optional[str] = None
    failed_auth_count: int = 0

    def prune(self, now_ts: float, keep_seconds: int = 3600) -> None:
        cutoff = now_ts - keep_seconds
        while self.recent and self.recent[0].ts < cutoff:
            self.recent.popleft()

    def window(self, now_ts: float, seconds: int) -> List[Activity]:
        cutoff = now_ts - seconds
        return [x for x in self.recent if x.ts >= cutoff]

    def window_count(self, now_ts: float, seconds: int) -> int:
        cutoff = now_ts - seconds
        return sum(1 for x in self.recent if x.ts >= cutoff)

    def window_amount(self, now_ts: float, seconds: int) -> float:
        cutoff = now_ts - seconds
        return sum(x.amount for x in self.recent if x.ts >= cutoff)

    def window_flow(self, now_ts: float, seconds: int) -> Tuple[float, float]:
        cutoff = now_ts - seconds
        inflow = 0.0
        outflow = 0.0
        for x in self.recent:
            if x.ts < cutoff:
                continue
            if x.direction == "IN":
                inflow += x.amount
            else:
                outflow += x.amount
        return inflow, outflow


# ---------------------------------------------------------------------------
# Small graph-style state
# ---------------------------------------------------------------------------

@dataclass
class GraphState:
    sender_receivers: Dict[str, Set[str]] = field(
        default_factory=lambda: defaultdict(set)
    )
    receiver_senders: Dict[str, Set[str]] = field(
        default_factory=lambda: defaultdict(set)
    )
    device_accounts: Dict[str, Set[str]] = field(
        default_factory=lambda: defaultdict(set)
    )
    recent_edges: Dict[Tuple[str, str], float] = field(default_factory=dict)

    def features(
        self,
        sender: str,
        receiver: str,
        device: str,
        now_ts: float,
    ) -> Dict[str, float]:
        receiver_unique_senders = len(self.receiver_senders.get(receiver, set()))
        sender_unique_receivers = len(self.sender_receivers.get(sender, set()))
        shared_device_count = len(self.device_accounts.get(device, set()))

        # A fast proxy for a short cycle: B recently paid A and now A pays B.
        reverse_ts = self.recent_edges.get((receiver, sender))
        rapid_cycle = (
            1.0
            if reverse_ts is not None and 0 <= now_ts - reverse_ts <= 300
            else 0.0
        )

        # Bounded scalar risk signal used by the fusion layer.
        graph_risk = (
            0.25 * min(receiver_unique_senders / 8.0, 1.0)
            + 0.20 * min(sender_unique_receivers / 10.0, 1.0)
            + 0.30 * min(max(shared_device_count - 1, 0) / 4.0, 1.0)
            + 0.25 * rapid_cycle
        )

        return {
            "receiver_unique_senders": float(receiver_unique_senders),
            "sender_unique_receivers": float(sender_unique_receivers),
            "shared_device_count": float(shared_device_count),
            "rapid_cycle_flag": rapid_cycle,
            "graph_risk": clamp(graph_risk),
        }

    def update(
        self,
        sender: str,
        receiver: str,
        device: str,
        now_ts: float,
    ) -> None:
        self.sender_receivers[sender].add(receiver)
        self.receiver_senders[receiver].add(sender)
        self.device_accounts[device].add(sender)
        self.recent_edges[(sender, receiver)] = now_ts


# ---------------------------------------------------------------------------
# Main fraud engine
# ---------------------------------------------------------------------------

class FraudEngine:
    def __init__(
        self,
        *,
        state_dir: Path = STATE_DIR,
        retrain_every: int = 80,
        auto_load_model: bool = True,
    ) -> None:
        DATA_DIR.mkdir(exist_ok=True)
        state_dir.mkdir(exist_ok=True)

        self.state_dir = state_dir
        self.profiles = read_json(PROFILES_PATH, {})
        self.screening = read_json(SCREENING_PATH, {})

        self.accounts: Dict[str, AccountState] = {}
        self.graph = GraphState()

        self.models = FraudModels(state_dir=state_dir)
        if auto_load_model:
            try:
                self.models.load()
            except Exception as exc:
                print(f"[model] starting without saved model: {exc}")

        self.predictions: Dict[str, dict] = {}
        self.pending_labels: Dict[str, dict] = {}
        self.processed_transactions: Set[str] = set()
        self.processed_labels: Set[str] = set()

        self.labeled_rows: List[dict] = []
        self.labeled_y: List[int] = []
        self.labels_since_retrain = 0
        self.retrain_every = max(30, retrain_every)

        self.total_decisions = 0
        self.total_labels = 0
        self.action_counts: Dict[str, int] = defaultdict(int)
        self.latencies_ms: Deque[float] = deque(maxlen=5000)

        self._bootstrap_from_disk()

    # ------------------------------------------------------------------
    # Bootstrap / state
    # ------------------------------------------------------------------
    def _bootstrap_from_disk(self) -> None:
        # Avoid duplicate processing after restart.
        for row in iter_jsonl(DECISIONS_PATH) or []:
            txid = row.get("transaction_id")
            if txid:
                self.processed_transactions.add(txid)
                self.action_counts[row.get("action", "UNKNOWN")] += 1

        for row in iter_jsonl(PREDICTIONS_PATH) or []:
            txid = row.get("transaction_id")
            if txid:
                self.predictions[txid] = row

        for row in iter_jsonl(LABELED_PATH) or []:
            txid = row.get("transaction_id")
            features = row.get("features")
            label = row.get("label")
            if txid:
                self.processed_labels.add(txid)
            if isinstance(features, dict) and label in (0, 1):
                self.labeled_rows.append(features)
                self.labeled_y.append(int(label))

    def account(self, account_id: str) -> AccountState:
        if account_id in self.accounts:
            return self.accounts[account_id]

        p = self.profiles.get(account_id, {})
        s = AccountState(
            account_id=account_id,
            home_country=p.get("home_country", "IN"),
            known_devices=set(p.get("usual_devices", [])),
            known_countries={p.get("home_country", "IN")},
            known_beneficiaries=set(p.get("usual_beneficiaries", [])),
        )

        # Seed amount behavior from the profile with a tiny pseudo-history.
        mean = finite(p.get("mean_amount"), 0.0)
        std = finite(p.get("amount_std"), max(mean * 0.5, 1.0))
        if mean > 0:
            # RunningStats can't directly accept a supplied std, so use symmetric
            # pseudo-points to create a stable initial baseline.
            s.amount_stats.update(max(1.0, mean - std))
            s.amount_stats.update(mean)
            s.amount_stats.update(mean + std)

        self.accounts[account_id] = s
        return s

    def screening_status(self, account_id: str) -> dict:
        value = self.screening.get(account_id, {})
        return {
            "sanctioned": bool(value.get("sanctioned", False)),
            "blacklisted": bool(value.get("blacklisted", False)),
            "source": value.get("source"),
        }

    # ------------------------------------------------------------------
    # Feature engineering
    # ------------------------------------------------------------------
    def build_features(self, tx: Mapping) -> Tuple[dict, dict]:
        sender = str(tx["sender_id"])
        receiver = str(tx["receiver_id"])
        device = str(tx.get("device_id") or "UNKNOWN")
        country = str(tx.get("country") or "UNKNOWN")
        amount = finite(tx.get("amount"), 0.0)
        ts = parse_ts(str(tx["timestamp"]))

        sender_state = self.account(sender)
        sender_state.prune(ts)

        receiver_state = self.account(receiver)
        receiver_state.prune(ts)

        mean = sender_state.amount_stats.mean
        std = sender_state.amount_stats.std

        if mean <= 0:
            profile = self.profiles.get(sender, {})
            mean = finite(profile.get("mean_amount"), max(amount, 1.0))
            std = finite(profile.get("amount_std"), max(mean * 0.5, 1.0))

        std = max(std, 1.0)
        amount_zscore = (amount - mean) / std
        amount_vs_mean = amount / max(mean, 1.0)

        device_new = 0.0 if device in sender_state.known_devices else 1.0
        country_new = 0.0 if country in sender_state.known_countries else 1.0
        beneficiary_new = (
            0.0 if receiver in sender_state.known_beneficiaries else 1.0
        )

        seconds_since_last = (
            max(0.0, ts - sender_state.last_tx_ts)
            if sender_state.last_tx_ts is not None
            else 3600.0
        )

        tx_count_1m = sender_state.window_count(ts, 60)
        tx_count_5m = sender_state.window_count(ts, 300)
        tx_count_1h = sender_state.window_count(ts, 3600)

        amount_sum_5m = sender_state.window_amount(ts, 300)
        amount_sum_1h = sender_state.window_amount(ts, 3600)

        inflow_5m, outflow_5m = sender_state.window_flow(ts, 300)
        flow_ratio = inflow_5m / max(outflow_5m, 1.0)

        dt = datetime.fromtimestamp(ts, tz=timezone.utc)
        hour_angle = 2.0 * math.pi * (dt.hour + dt.minute / 60.0) / 24.0

        sender_screen = self.screening_status(sender)
        receiver_screen = self.screening_status(receiver)

        graph = self.graph.features(sender, receiver, device, ts)

        features = {
            # transaction
            "log_amount": safe_log1p(amount),
            "hour_sin": math.sin(hour_angle),
            "hour_cos": math.cos(hour_angle),
            "is_international": 1.0 if country != sender_state.home_country else 0.0,

            # behavior
            "amount_zscore": float(amount_zscore),
            "amount_vs_mean": float(amount_vs_mean),
            "device_new": device_new,
            "country_new": country_new,
            "beneficiary_new": beneficiary_new,
            "seconds_since_last_tx_log": safe_log1p(seconds_since_last),

            # velocity
            # +1 includes the transaction currently being scored.
            "tx_count_1m": float(tx_count_1m + 1),
            "tx_count_5m": float(tx_count_5m + 1),
            "tx_count_1h": float(tx_count_1h + 1),
            "amount_sum_5m_log": safe_log1p(amount_sum_5m + amount),
            "amount_sum_1h_log": safe_log1p(amount_sum_1h + amount),

            # flow
            "inflow_5m_log": safe_log1p(inflow_5m),
            "outflow_5m_log": safe_log1p(outflow_5m + amount),
            "inflow_outflow_ratio": float(flow_ratio),

            # graph
            **graph,

            # screening
            "sender_sanctioned": float(sender_screen["sanctioned"]),
            "receiver_sanctioned": float(receiver_screen["sanctioned"]),
            "sender_blacklisted": float(sender_screen["blacklisted"]),
            "receiver_blacklisted": float(receiver_screen["blacklisted"]),
        }

        context = {
            "sender_screening": sender_screen,
            "receiver_screening": receiver_screen,
            "amount_mean_before": mean,
            "amount_std_before": std,
            "sender_home_country": sender_state.home_country,
        }
        return features, context

    # ------------------------------------------------------------------
    # Deterministic rules
    # ------------------------------------------------------------------
    def evaluate_rules(
        self,
        tx: Mapping,
        features: dict,
        context: dict,
    ) -> Tuple[float, List[str], bool]:
        risk = 0.0
        reasons: List[str] = []
        hard_block = False

        if features["sender_sanctioned"] or features["receiver_sanctioned"]:
            reasons.append("SANCTIONS_HIT")
            hard_block = True
            risk = 1.0

        if features["sender_blacklisted"] or features["receiver_blacklisted"]:
            reasons.append("BLACKLIST_HIT")
            # blacklist is a hard-control signal in this MVP
            hard_block = True
            risk = 1.0

        amount_rule = (
            abs(features["amount_zscore"]) >= 5.0
            or features["amount_vs_mean"] >= 8.0
        )
        if amount_rule:
            risk += 0.30
            reasons.append("AMOUNT_EXTREME")

        velocity_rule = (
            features["tx_count_1m"] >= 5
            or features["tx_count_5m"] >= 10
        )
        if velocity_rule:
            risk += 0.30
            reasons.append("HIGH_VELOCITY")

        geography_rule = bool(
            features["country_new"] and features["is_international"]
        )
        if geography_rule:
            risk += 0.15
            reasons.append("NEW_INTERNATIONAL_GEO")

        if features["device_new"]:
            risk += 0.10
            reasons.append("NEW_DEVICE")

        if features["beneficiary_new"]:
            risk += 0.10
            reasons.append("NEW_BENEFICIARY")

        if features["rapid_cycle_flag"]:
            risk += 0.20
            reasons.append("RAPID_CYCLE")

        if features["shared_device_count"] >= 3:
            risk += 0.15
            reasons.append("SHARED_DEVICE_CLUSTER")

        features["velocity_rule"] = float(velocity_rule)
        features["amount_rule"] = float(amount_rule)
        features["geography_rule"] = float(geography_rule)
        features["screening_rule"] = float(
            features["sender_sanctioned"]
            or features["receiver_sanctioned"]
            or features["sender_blacklisted"]
            or features["receiver_blacklisted"]
        )
        features["rule_risk"] = clamp(risk)

        return clamp(risk), reasons, hard_block

    # ------------------------------------------------------------------
    # Fusion + decision
    # ------------------------------------------------------------------
    @staticmethod
    def fuse_risk(
        fraud_probability: float,
        anomaly_score: float,
        rule_risk: float,
        graph_risk: float,
        hard_block: bool,
    ) -> float:
        if hard_block:
            return 1.0

        return clamp(
            0.55 * fraud_probability
            + 0.20 * anomaly_score
            + 0.20 * rule_risk
            + 0.05 * graph_risk
        )

    @staticmethod
    def decide(
        composite_risk: float,
        hard_block: bool,
        reason_codes: List[str],
    ) -> str:
        # Screening policy is evaluated before fraud policy.
        if "SANCTIONS_HIT" in reason_codes:
            return "DECLINE"

        if "BLACKLIST_HIT" in reason_codes:
            return "HOLD"

        if hard_block:
            return "HOLD"

        # Deterministic velocity controls should never silently become ALLOW
        # just because a weighted fusion score is still warming up.
        minimum_flag = any(
            reason in reason_codes
            for reason in ("HIGH_VELOCITY", "RAPID_CYCLE", "SHARED_DEVICE_CLUSTER")
        )

        if composite_risk >= 0.85:
            return "DECLINE"
        if composite_risk >= 0.65:
            return "HOLD"
        if composite_risk >= 0.45 or minimum_flag:
            return "FLAG"
        return "ALLOW"

    # ------------------------------------------------------------------
    # State update after scoring
    # ------------------------------------------------------------------
    def update_state_after_decision(self, tx: Mapping, action: str) -> None:
        sender = str(tx["sender_id"])
        receiver = str(tx["receiver_id"])
        device = str(tx.get("device_id") or "UNKNOWN")
        country = str(tx.get("country") or "UNKNOWN")
        amount = finite(tx.get("amount"), 0.0)
        ts = parse_ts(str(tx["timestamp"]))

        s = self.account(sender)
        r = self.account(receiver)

        # Attempts always count toward sender velocity. This lets repeated blocked
        # attempts remain visible to the next transaction.
        s.recent.append(Activity(ts=ts, amount=amount, direction="OUT"))

        # Only executed/accepted traffic should teach the trusted behavioural
        # baseline. A declined fraud attempt must not instantly make its device,
        # beneficiary, country or amount "normal".
        accepted = action in {"ALLOW", "FLAG"}
        if accepted:
            s.amount_stats.update(amount)
            r.recent.append(Activity(ts=ts, amount=amount, direction="IN"))
            s.known_devices.add(device)
            s.known_countries.add(country)
            s.known_beneficiaries.add(receiver)

        s.last_tx_ts = ts
        s.last_country = country

        if str(tx.get("auth_result", "SUCCESS")).upper() != "SUCCESS":
            s.failed_auth_count += 1

        # Attempted relationships are still useful fraud-network evidence.
        self.graph.update(sender, receiver, device, ts)

    # ------------------------------------------------------------------
    # Transaction scoring
    # ------------------------------------------------------------------
    def process_transaction(
        self,
        tx: Mapping,
        *,
        persist: bool = True,
        allow_duplicate: bool = False,
    ) -> Optional[dict]:
        txid = str(tx["transaction_id"])

        if not allow_duplicate and txid in self.processed_transactions:
            return None

        started = time.perf_counter()

        features, context = self.build_features(tx)
        rule_risk, reasons, hard_block = self.evaluate_rules(tx, features, context)

        score = self.models.predict(features, learn_anomaly=True)

        composite = self.fuse_risk(
            score.fraud_probability,
            score.anomaly_score,
            rule_risk,
            features["graph_risk"],
            hard_block,
        )
        action = self.decide(composite, hard_block, reasons)

        if score.anomaly_score >= 0.75:
            reasons.append("BEHAVIORAL_ANOMALY")
        if score.fraud_probability >= 0.70:
            reasons.append("HIGH_MODEL_PROBABILITY")
        if features["graph_risk"] >= 0.60:
            reasons.append("GRAPH_RISK")

        # Stable order without duplicates.
        reasons = list(dict.fromkeys(reasons))

        self.update_state_after_decision(tx, action)

        latency_ms = (time.perf_counter() - started) * 1000.0

        decision = {
            "transaction_id": txid,
            "timestamp": tx["timestamp"],
            "sender_id": tx["sender_id"],
            "receiver_id": tx["receiver_id"],
            "amount": finite(tx.get("amount")),
            "channel": tx.get("channel"),
            "country": tx.get("country"),
            "scenario": tx.get("scenario"),

            "anomaly_score": round(score.anomaly_score, 6),
            "raw_fraud_probability": round(score.raw_fraud_probability, 6),
            "fraud_probability": round(score.fraud_probability, 6),
            "online_fraud_probability": round(score.online_fraud_probability, 6),
            "online_model_ready": bool(score.online_model_ready),

            "rule_risk": round(rule_risk, 6),
            "graph_risk": round(features["graph_risk"], 6),
            "composite_risk": round(composite, 6),

            "screening": {
                "sender": context["sender_screening"],
                "receiver": context["receiver_screening"],
            },

            "action": action,
            "reason_codes": reasons,

            "latency_ms": round(latency_ms, 3),
            "model_version": (
                "lightgbm-v1" if score.lightgbm_ready else "cold-start-v1"
            ),
            "generated_at": utc_now_iso(),
        }

        prediction_record = {
            "transaction_id": txid,
            "timestamp": tx["timestamp"],
            "features": features,
            "decision": decision,
        }

        self.predictions[txid] = prediction_record
        self.processed_transactions.add(txid)

        self.total_decisions += 1
        self.action_counts[action] += 1
        self.latencies_ms.append(latency_ms)

        if persist:
            append_jsonl(DECISIONS_PATH, decision)
            append_jsonl(PREDICTIONS_PATH, prediction_record)

            # Investigation is asynchronous and must never block the machine
            # transaction decision. Only non-ALLOW outcomes enter the case queue.
            if action in {"FLAG", "HOLD", "DECLINE"}:
                append_jsonl(
                    CASE_QUEUE_PATH,
                    {
                        "case_id": f"CASE-{txid}",
                        "queued_at": utc_now_iso(),
                        "decision": decision,
                    },
                )

        # A streaming label connector may race slightly ahead of its prediction.
        # If so, learn it as soon as the matching transaction becomes available.
        pending = self.pending_labels.pop(txid, None)
        if pending is not None:
            self.process_label(pending, persist=persist)

        return decision

    # ------------------------------------------------------------------
    # Delayed label handling / continuous updates
    # ------------------------------------------------------------------
    def process_label(
        self,
        label_row: Mapping,
        *,
        persist: bool = True,
    ) -> Optional[dict]:
        txid = str(label_row["transaction_id"])

        if txid in self.processed_labels:
            return None

        pred = self.predictions.get(txid)
        if pred is None:
            self.pending_labels[txid] = dict(label_row)
            return {
                "transaction_id": txid,
                "status": "WAITING_FOR_PREDICTION",
            }

        label = int(label_row["label"])
        if label not in (0, 1):
            raise ValueError(f"Invalid label for {txid}: {label}")

        features = pred["features"]

        # Online anomaly-state update through the stable model interface.
        self.models.learn_online(features, label)

        self.labeled_rows.append(features)
        self.labeled_y.append(label)
        self.labels_since_retrain += 1
        self.total_labels += 1
        self.processed_labels.add(txid)

        labeled_record = {
            "transaction_id": txid,
            "label": label,
            "source": label_row.get("source"),
            "available_at": label_row.get("available_at"),
            "features": features,
            "previous_action": pred["decision"].get("action"),
            "previous_risk": pred["decision"].get("composite_risk"),
        }

        if persist:
            append_jsonl(LABELED_PATH, labeled_record)

        retrain_result = None
        if (
            self.labels_since_retrain >= self.retrain_every
            and len(self.labeled_rows) >= 30
            and len(set(self.labeled_y)) >= 2
        ):
            try:
                retrain_result = self.models.retrain_lightgbm(
                    self.labeled_rows,
                    self.labeled_y,
                    calibrate=True,
                )
                self.labels_since_retrain = 0
                print(f"[retrain] promoted new LightGBM model: {retrain_result}")
            except Exception as exc:
                print(f"[retrain] skipped/failed: {exc}")

        if self.total_labels % 25 == 0:
            try:
                self.models.save()
            except Exception as exc:
                print(f"[model] save warning: {exc}")

        return {
            "transaction_id": txid,
            "status": "LEARNED",
            "label": label,
            "retrained": retrain_result is not None,
            "retrain_metrics": retrain_result,
        }

    # ------------------------------------------------------------------
    # Metrics / explanations
    # ------------------------------------------------------------------
    def metrics(self) -> dict:
        lat = list(self.latencies_ms)
        if lat:
            ordered = sorted(lat)

            def pct(p: float) -> float:
                idx = int(round((len(ordered) - 1) * p))
                return ordered[idx]

            latency = {
                "mean_ms": round(statistics.fmean(lat), 3),
                "p50_ms": round(pct(0.50), 3),
                "p95_ms": round(pct(0.95), 3),
                "p99_ms": round(pct(0.99), 3),
            }
        else:
            latency = {
                "mean_ms": 0.0,
                "p50_ms": 0.0,
                "p95_ms": 0.0,
                "p99_ms": 0.0,
            }

        result = {
            "decisions_this_run": self.total_decisions,
            "labels_this_run": self.total_labels,
            "actions": dict(self.action_counts),
            "latency": latency,
            "lightgbm_ready": self.models.lightgbm_ready,
            "online_model_ready": self.models.online_labels >= 20,
            "online_labels": self.models.online_labels,
            "labeled_examples": len(self.labeled_rows),
            "generated_at": utc_now_iso(),
        }

        with METRICS_PATH.open("w", encoding="utf-8") as f:
            json.dump(result, f, indent=2)

        return result

    @staticmethod
    def case_summary(decision: Mapping) -> str:
        """
        Deterministic MVP explanation. Later this exact structured decision object
        can be grounded with policy/watchlist evidence and handed to an LLM.
        """
        reasons = decision.get("reason_codes") or ["NO_MAJOR_RISK_SIGNAL"]
        bullets = "\n".join(f"- {r.replace('_', ' ').title()}" for r in reasons)

        return (
            f"Transaction {decision['transaction_id']} -> {decision['action']}\n"
            f"Composite risk: {decision['composite_risk']:.3f}\n"
            f"Calibrated fraud probability: {decision['fraud_probability']:.3f}\n"
            f"Anomaly score: {decision['anomaly_score']:.3f}\n"
            f"Reasons:\n{bullets}"
        )


# ---------------------------------------------------------------------------
# Local runners
# ---------------------------------------------------------------------------

def process_existing_files(engine: FraudEngine) -> None:
    if not TX_PATH.exists():
        raise FileNotFoundError(
            f"{TX_PATH} not found. Run `python simulate.py --mode batch` first."
        )

    decisions = 0
    for tx in iter_jsonl(TX_PATH) or []:
        result = engine.process_transaction(tx)
        if result is not None:
            decisions += 1
            print(
                f"{result['transaction_id']} "
                f"{result['action']:<7} "
                f"risk={result['composite_risk']:.3f} "
                f"p={result['fraud_probability']:.3f} "
                f"anom={result['anomaly_score']:.3f} "
                f"{result['latency_ms']:.2f}ms"
            )

    learned = 0
    waiting: List[dict] = []

    for row in iter_jsonl(LABEL_PATH) or []:
        result = engine.process_label(row)
        if result is None:
            continue
        if result.get("status") == "LEARNED":
            learned += 1
        elif result.get("status") == "WAITING_FOR_PREDICTION":
            waiting.append(row)

    # Handle labels that appeared before their transaction during odd test setups.
    for row in waiting:
        result = engine.process_label(row)
        if result and result.get("status") == "LEARNED":
            learned += 1

    try:
        engine.models.save()
    except Exception as exc:
        print(f"[model] save warning: {exc}")

    print(f"\nProcessed {decisions} new transaction(s), {learned} new label(s).")
    print(json.dumps(engine.metrics(), indent=2))


def tail_jsonl(
    path: Path,
    position: int,
) -> Tuple[List[dict], int]:
    if not path.exists():
        return [], position

    rows: List[dict] = []

    with path.open("r", encoding="utf-8") as f:
        f.seek(position)

        while True:
            line_start = f.tell()
            raw = f.readline()
            if not raw:
                break

            if not raw.endswith("\n"):
                # Partial line: retry from this location next poll.
                f.seek(line_start)
                break

            raw = raw.strip()
            if not raw:
                continue

            try:
                rows.append(json.loads(raw))
            except json.JSONDecodeError:
                continue

        return rows, f.tell()


def stream_local(engine: FraudEngine, poll_seconds: float = 0.20) -> None:
    """
    Easy local deployment mode.

    `simulate.py --mode stream` appends JSONL.
    This process tails the same files and scores events immediately.

    Pathway mode below can replace the tailer without changing FraudEngine.
    """
    print("Fraud engine running in local streaming mode. Ctrl+C to stop.")
    print(f"transactions <- {TX_PATH}")
    print(f"labels       <- {LABEL_PATH}")
    print(f"decisions    -> {DECISIONS_PATH}")

    # Start from the beginning and let transaction/label IDs provide idempotency.
    # This prevents labels from referring to the few events emitted before the
    # engine process started.
    tx_pos = 0
    label_pos = 0

    last_metrics = time.time()

    try:
        while True:
            tx_rows, tx_pos = tail_jsonl(TX_PATH, tx_pos)
            for tx in tx_rows:
                result = engine.process_transaction(tx)
                if result:
                    print(
                        f"{result['transaction_id']} "
                        f"{result['action']:<7} "
                        f"risk={result['composite_risk']:.3f} "
                        f"{result['latency_ms']:.2f}ms "
                        f"{','.join(result['reason_codes'][:3])}"
                    )

            label_rows, label_pos = tail_jsonl(LABEL_PATH, label_pos)
            for label in label_rows:
                engine.process_label(label)

            if time.time() - last_metrics >= 10:
                metrics = engine.metrics()
                print(
                    "[metrics] "
                    f"n={metrics['decisions_this_run']} "
                    f"p95={metrics['latency']['p95_ms']:.2f}ms "
                    f"model={'LightGBM' if metrics['lightgbm_ready'] else 'cold-start'}"
                )
                last_metrics = time.time()

            time.sleep(max(0.02, poll_seconds))

    except KeyboardInterrupt:
        print("\nStopping fraud engine...")
        try:
            engine.models.save()
        except Exception as exc:
            print(f"[model] save warning: {exc}")
        print(json.dumps(engine.metrics(), indent=2))


# ---------------------------------------------------------------------------
# Optional Pathway ingestion runner
# ---------------------------------------------------------------------------

def run_pathway(engine: FraudEngine) -> None:
    """
    Pathway-backed streaming ingress.

    This keeps the MVP simple:
      Pathway = connector + live streaming table + output sink
      FraudEngine = state/features/models/policy

    We use a synchronous UDF because FraudEngine is intentionally stateful.
    The transaction JSONL source is append-only in the demo.
    """
    try:
        import pathway as pw
    except ImportError as exc:
        raise SystemExit(
            "Pathway is not installed. Run `pip install pathway` or install "
            "requirements.txt, then retry `python app.py --mode pathway`."
        ) from exc

    class TransactionSchema(pw.Schema):
        transaction_id: str = pw.column_definition(primary_key=True)
        timestamp: str
        sender_id: str
        receiver_id: str
        amount: float
        channel: str
        merchant_id: Optional[str]
        device_id: str
        ip: str
        country: str
        currency: str
        direction: str
        auth_result: str
        scenario: str

    class LabelSchema(pw.Schema):
        transaction_id: str = pw.column_definition(primary_key=True)
        label: int
        source: str
        available_at: str
        note: str

    @pw.udf(executor=pw.udfs.sync_executor())
    def score_transaction(
        transaction_id: str,
        timestamp: str,
        sender_id: str,
        receiver_id: str,
        amount: float,
        channel: str,
        merchant_id: Optional[str],
        device_id: str,
        ip: str,
        country: str,
        currency: str,
        direction: str,
        auth_result: str,
        scenario: str,
    ) -> str:
        tx = {
            "transaction_id": transaction_id,
            "timestamp": timestamp,
            "sender_id": sender_id,
            "receiver_id": receiver_id,
            "amount": amount,
            "channel": channel,
            "merchant_id": merchant_id,
            "device_id": device_id,
            "ip": ip,
            "country": country,
            "currency": currency,
            "direction": direction,
            "auth_result": auth_result,
            "scenario": scenario,
        }

        result = engine.process_transaction(tx, persist=True)
        if result is None:
            # A restart can replay an already-seen id. Return a small idempotent event.
            return json.dumps(
                {
                    "transaction_id": transaction_id,
                    "status": "ALREADY_PROCESSED",
                },
                separators=(",", ":"),
            )

        return json.dumps(result, separators=(",", ":"))

    @pw.udf(executor=pw.udfs.sync_executor())
    def apply_label(
        transaction_id: str,
        label: int,
        source: str,
        available_at: str,
        note: str,
    ) -> str:
        result = engine.process_label(
            {
                "transaction_id": transaction_id,
                "label": label,
                "source": source,
                "available_at": available_at,
                "note": note,
            },
            persist=True,
        )
        return json.dumps(
            result or {
                "transaction_id": transaction_id,
                "status": "ALREADY_PROCESSED",
            },
            separators=(",", ":"),
        )

    transactions = pw.io.jsonlines.read(
        str(TX_PATH),
        schema=TransactionSchema,
        mode="streaming",
        name="fraud-transactions",
    )

    scored = transactions.select(
        transaction_id=pw.this.transaction_id,
        decision_json=score_transaction(
            pw.this.transaction_id,
            pw.this.timestamp,
            pw.this.sender_id,
            pw.this.receiver_id,
            pw.this.amount,
            pw.this.channel,
            pw.this.merchant_id,
            pw.this.device_id,
            pw.this.ip,
            pw.this.country,
            pw.this.currency,
            pw.this.direction,
            pw.this.auth_result,
            pw.this.scenario,
        ),
    )

    labels = pw.io.jsonlines.read(
        str(LABEL_PATH),
        schema=LabelSchema,
        mode="streaming",
        name="fraud-labels",
    )

    feedback = labels.select(
        transaction_id=pw.this.transaction_id,
        feedback_json=apply_label(
            pw.this.transaction_id,
            pw.this.label,
            pw.this.source,
            pw.this.available_at,
            pw.this.note,
        ),
    )

    pw.io.jsonlines.write(scored, str(PATHWAY_OUTPUT_PATH))
    pw.io.jsonlines.write(feedback, str(PATHWAY_FEEDBACK_PATH))

    print("Pathway fraud stream started.")
    print(f"transactions <- {TX_PATH}")
    print(f"labels       <- {LABEL_PATH}")
    print(f"decisions    -> {PATHWAY_OUTPUT_PATH}")
    print(f"feedback     -> {PATHWAY_FEEDBACK_PATH}")
    pw.run()


def process_labels_only(engine: FraudEngine) -> None:
    learned = 0
    waiting = 0

    for row in iter_jsonl(LABEL_PATH) or []:
        result = engine.process_label(row)
        if result is None:
            continue
        if result.get("status") == "LEARNED":
            learned += 1
        else:
            waiting += 1

    try:
        engine.models.save()
    except Exception as exc:
        print(f"[model] save warning: {exc}")

    print(f"labels learned={learned}, waiting={waiting}")
    print(json.dumps(engine.metrics(), indent=2))


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Minimal real-time fraud engine")
    p.add_argument(
        "--mode",
        choices=["batch", "stream", "pathway", "labels"],
        default="batch",
        help=(
            "batch=process existing files, "
            "stream=tail JSONL locally, "
            "pathway=Pathway streaming connector, "
            "labels=apply delayed labels only"
        ),
    )
    p.add_argument("--poll", type=float, default=0.20)
    p.add_argument("--retrain-every", type=int, default=80)
    p.add_argument(
        "--reset-output",
        action="store_true",
        help="clear decisions/predictions/labeled state before this run",
    )
    return p.parse_args()


def reset_outputs() -> None:
    for path in [
        DECISIONS_PATH,
        PREDICTIONS_PATH,
        LABELED_PATH,
        METRICS_PATH,
        PATHWAY_OUTPUT_PATH,
        PATHWAY_FEEDBACK_PATH,
        CASE_QUEUE_PATH,
    ]:
        if path.exists():
            path.unlink()

    # Model state is deliberately preserved; delete state/online.pkl and
    # state/lightgbm.txt manually if a completely fresh model is desired.


if __name__ == "__main__":
    args = parse_args()

    DATA_DIR.mkdir(exist_ok=True)
    STATE_DIR.mkdir(exist_ok=True)

    if args.reset_output:
        reset_outputs()

    engine = FraudEngine(retrain_every=args.retrain_every)

    if args.mode == "batch":
        process_existing_files(engine)
    elif args.mode == "stream":
        stream_local(engine, poll_seconds=args.poll)
    elif args.mode == "pathway":
        run_pathway(engine)
    else:
        process_labels_only(engine)
