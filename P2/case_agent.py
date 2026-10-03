from __future__ import annotations

"""
Asynchronous investigation / case-agent layer.

This process is intentionally OUTSIDE the transaction hot path.

Input:
    state/case_queue.jsonl

Output:
    state/cases.jsonl
    state/analyst_notifications.jsonl
    state/sar_drafts.jsonl

It never changes ALLOW / FLAG / HOLD / DECLINE. It only:
    - gathers current pipeline evidence
    - creates an analyst-facing case
    - produces a grounded investigation summary
    - produces a reviewable SAR-style draft

Optional LLM:
    Set:
        CASE_LLM_URL
        CASE_LLM_MODEL
        CASE_LLM_API_KEY   (optional)

The endpoint is expected to be OpenAI-compatible:
    POST {CASE_LLM_URL}
    {
      "model": "...",
      "messages": [...],
      "temperature": 0.1
    }

If no endpoint is configured, the system uses a deterministic grounded draft.
"""

import argparse
import json
import os
import time
import urllib.error
import urllib.request
from collections import defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Deque, Dict, Iterable, List, Mapping, Optional


ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
STATE_DIR = ROOT / "state"

CASE_QUEUE_PATH = STATE_DIR / "case_queue.jsonl"
CASES_PATH = STATE_DIR / "cases.jsonl"
NOTIFICATIONS_PATH = STATE_DIR / "analyst_notifications.jsonl"
SAR_DRAFTS_PATH = STATE_DIR / "sar_drafts.jsonl"

TX_PATH = DATA_DIR / "transactions.jsonl"
SCREENING_PATH = DATA_DIR / "screening.json"
PROFILES_PATH = DATA_DIR / "profiles.json"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def append_jsonl(path: Path, row: Mapping) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(dict(row), separators=(",", ":"), default=str) + "\n")
        f.flush()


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
                continue


def read_json(path: Path, default):
    if not path.exists():
        return default
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def tail_jsonl(path: Path, position: int) -> tuple[list[dict], int]:
    if not path.exists():
        return [], position

    rows: list[dict] = []
    with path.open("r", encoding="utf-8") as f:
        f.seek(position)
        while True:
            line_start = f.tell()
            raw = f.readline()
            if not raw:
                break

            if not raw.endswith("\n"):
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


class EvidenceStore:
    """
    Small local case-evidence store.

    This is not a second decision engine. It simply reconstructs enough
    transaction / customer / screening context for analyst review.
    """

    def __init__(self) -> None:
        self.profiles = read_json(PROFILES_PATH, {})
        self.screening = read_json(SCREENING_PATH, {})

        self.tx_by_id: Dict[str, dict] = {}
        self.recent_by_account: Dict[str, Deque[dict]] = defaultdict(
            lambda: deque(maxlen=20)
        )

        self._load_transactions()

    def _load_transactions(self) -> None:
        for tx in iter_jsonl(TX_PATH) or []:
            self.add_transaction(tx)

    def refresh_transactions(self) -> None:
        # MVP simplicity: reload only if a requested transaction is missing.
        self.tx_by_id.clear()
        self.recent_by_account.clear()
        self._load_transactions()

    def add_transaction(self, tx: Mapping) -> None:
        tx = dict(tx)
        txid = str(tx.get("transaction_id", ""))
        sender = str(tx.get("sender_id", ""))
        receiver = str(tx.get("receiver_id", ""))

        if txid:
            self.tx_by_id[txid] = tx
        if sender:
            self.recent_by_account[sender].append(tx)
        if receiver:
            self.recent_by_account[receiver].append(tx)

    def transaction(self, txid: str) -> Optional[dict]:
        tx = self.tx_by_id.get(txid)
        if tx is None:
            self.refresh_transactions()
            tx = self.tx_by_id.get(txid)
        return tx

    def screening_status(self, account_id: str) -> dict:
        x = self.screening.get(account_id, {})
        return {
            "sanctioned": bool(x.get("sanctioned", False)),
            "blacklisted": bool(x.get("blacklisted", False)),
            "source": x.get("source"),
        }

    def recent_activity(
        self,
        account_id: str,
        *,
        exclude_txid: Optional[str] = None,
        limit: int = 8,
    ) -> List[dict]:
        rows = list(self.recent_by_account.get(account_id, []))
        if exclude_txid:
            rows = [x for x in rows if x.get("transaction_id") != exclude_txid]
        return rows[-limit:]


class CaseAgent:
    def __init__(self) -> None:
        STATE_DIR.mkdir(exist_ok=True)

        self.evidence = EvidenceStore()
        self.processed_case_ids = set()

        for row in iter_jsonl(CASES_PATH) or []:
            case_id = row.get("case_id")
            if case_id:
                self.processed_case_ids.add(case_id)

        self.llm_url = os.getenv("CASE_LLM_URL", "").strip()
        self.llm_model = os.getenv("CASE_LLM_MODEL", "").strip()
        self.llm_api_key = os.getenv("CASE_LLM_API_KEY", "").strip()

    # ------------------------------------------------------------------
    # Evidence gathering
    # ------------------------------------------------------------------
    def build_evidence(self, queued: Mapping) -> dict:
        decision = dict(queued["decision"])
        txid = str(decision["transaction_id"])

        tx = self.evidence.transaction(txid) or {
            "transaction_id": txid,
            "sender_id": decision.get("sender_id"),
            "receiver_id": decision.get("receiver_id"),
            "amount": decision.get("amount"),
            "channel": decision.get("channel"),
            "country": decision.get("country"),
            "timestamp": decision.get("timestamp"),
        }

        sender = str(tx.get("sender_id", ""))
        receiver = str(tx.get("receiver_id", ""))

        sender_profile = self.evidence.profiles.get(sender, {})
        receiver_profile = self.evidence.profiles.get(receiver, {})

        recent_sender = self.evidence.recent_activity(
            sender,
            exclude_txid=txid,
            limit=8,
        )
        recent_receiver = self.evidence.recent_activity(
            receiver,
            exclude_txid=txid,
            limit=8,
        )

        return {
            "transaction": tx,
            "decision": decision,

            "sender_profile": {
                "account_id": sender,
                "home_country": sender_profile.get("home_country"),
                "mean_amount": sender_profile.get("mean_amount"),
                "amount_std": sender_profile.get("amount_std"),
                "usual_channels": sender_profile.get("usual_channels", []),
                "usual_devices": sender_profile.get("usual_devices", []),
                "usual_beneficiaries": sender_profile.get(
                    "usual_beneficiaries",
                    [],
                ),
                "risk_tier": sender_profile.get("risk_tier"),
            },

            "receiver_profile": {
                "account_id": receiver,
                "home_country": receiver_profile.get("home_country"),
                "risk_tier": receiver_profile.get("risk_tier"),
            },

            "sender_screening": self.evidence.screening_status(sender),
            "receiver_screening": self.evidence.screening_status(receiver),

            "recent_sender_activity": recent_sender,
            "recent_receiver_activity": recent_receiver,

            "pipeline_evidence": {
                "fraud_probability": decision.get("fraud_probability"),
                "online_fraud_probability": decision.get(
                    "online_fraud_probability"
                ),
                "anomaly_score": decision.get("anomaly_score"),
                "rule_risk": decision.get("rule_risk"),
                "graph_risk": decision.get("graph_risk"),
                "composite_risk": decision.get("composite_risk"),
                "reason_codes": decision.get("reason_codes", []),
                "model_version": decision.get("model_version"),
            },
        }

    # ------------------------------------------------------------------
    # Deterministic grounded case / SAR generation
    # ------------------------------------------------------------------
    def grounded_summary(self, evidence: Mapping) -> str:
        tx = evidence["transaction"]
        dec = evidence["decision"]
        pipe = evidence["pipeline_evidence"]

        reasons = ", ".join(pipe.get("reason_codes") or ["none"])

        sender_recent = evidence.get("recent_sender_activity", [])
        recent_summary = "No recent activity available."
        if sender_recent:
            recent_summary = "; ".join(
                (
                    f"{x.get('transaction_id')} "
                    f"{x.get('amount')} {x.get('currency', 'INR')} "
                    f"to {x.get('receiver_id')} via {x.get('channel')}"
                )
                for x in sender_recent[-5:]
            )

        return (
            f"Transaction {tx.get('transaction_id')} from account "
            f"{tx.get('sender_id')} to {tx.get('receiver_id')} for "
            f"{tx.get('amount')} {tx.get('currency', 'INR')} was assigned "
            f"the machine action {dec.get('action')}. "
            f"The composite risk score was {dec.get('composite_risk')}; "
            f"calibrated fraud probability was {dec.get('fraud_probability')}; "
            f"anomaly score was {dec.get('anomaly_score')}. "
            f"Recorded reason codes: {reasons}. "
            f"Sender screening status: "
            f"{json.dumps(evidence.get('sender_screening', {}), sort_keys=True)}. "
            f"Receiver screening status: "
            f"{json.dumps(evidence.get('receiver_screening', {}), sort_keys=True)}. "
            f"Recent sender activity: {recent_summary}"
        )

    def deterministic_sar_draft(self, evidence: Mapping) -> str:
        tx = evidence["transaction"]
        dec = evidence["decision"]
        reasons = dec.get("reason_codes") or []

        lines = [
            "DRAFT FOR HUMAN REVIEW — NOT FILED",
            "",
            "Subject / account:",
            f"- Sender account: {tx.get('sender_id')}",
            f"- Counterparty: {tx.get('receiver_id')}",
            "",
            "Transaction under review:",
            (
                f"- {tx.get('timestamp')}: {tx.get('amount')} "
                f"{tx.get('currency', 'INR')} via {tx.get('channel')} "
                f"to {tx.get('receiver_id')} from country {tx.get('country')}."
            ),
            "",
            "Automated risk evidence:",
            f"- Machine action: {dec.get('action')}",
            f"- Composite risk: {dec.get('composite_risk')}",
            f"- Calibrated P(fraud): {dec.get('fraud_probability')}",
            f"- Anomaly score: {dec.get('anomaly_score')}",
            f"- Rule risk: {dec.get('rule_risk')}",
            f"- Graph risk: {dec.get('graph_risk')}",
            f"- Reason codes: {', '.join(reasons) if reasons else 'None'}",
            "",
            "Screening evidence:",
            (
                "- Sender: "
                + json.dumps(
                    evidence.get("sender_screening", {}),
                    sort_keys=True,
                )
            ),
            (
                "- Receiver: "
                + json.dumps(
                    evidence.get("receiver_screening", {}),
                    sort_keys=True,
                )
            ),
            "",
            "Narrative:",
            self.grounded_summary(evidence),
            "",
            (
                "Analyst action required: validate the evidence, add any "
                "external findings, correct inaccuracies, and decide whether "
                "the case requires escalation or regulatory filing."
            ),
        ]

        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Optional LLM — grounded strictly in provided evidence
    # ------------------------------------------------------------------
    def llm_sar_draft(self, evidence: Mapping) -> Optional[str]:
        if not self.llm_url or not self.llm_model:
            return None

        system = (
            "You are a financial-crime investigation drafting assistant. "
            "Use ONLY the supplied JSON evidence. Do not infer missing facts. "
            "Do not claim a crime occurred. Produce a concise draft for human "
            "review with: transaction facts, risk evidence, screening evidence, "
            "recent activity, and open questions. Clearly mark the result as "
            "DRAFT FOR HUMAN REVIEW — NOT FILED."
        )

        payload = {
            "model": self.llm_model,
            "messages": [
                {"role": "system", "content": system},
                {
                    "role": "user",
                    "content": json.dumps(
                        evidence,
                        separators=(",", ":"),
                        default=str,
                    ),
                },
            ],
            "temperature": 0.1,
        }

        headers = {"Content-Type": "application/json"}
        if self.llm_api_key:
            headers["Authorization"] = f"Bearer {self.llm_api_key}"

        req = urllib.request.Request(
            self.llm_url,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )

        try:
            with urllib.request.urlopen(req, timeout=20) as response:
                body = json.loads(response.read().decode("utf-8"))

            return str(
                body["choices"][0]["message"]["content"]
            ).strip()
        except (
            urllib.error.URLError,
            urllib.error.HTTPError,
            KeyError,
            IndexError,
            TypeError,
            json.JSONDecodeError,
        ) as exc:
            print(f"[case-agent] LLM unavailable, using fallback: {exc}")
            return None

    # ------------------------------------------------------------------
    # Main case flow
    # ------------------------------------------------------------------
    def process_queue_item(self, queued: Mapping) -> Optional[dict]:
        decision = queued.get("decision")
        if not isinstance(decision, dict):
            return None

        txid = str(decision.get("transaction_id", ""))
        if not txid:
            return None

        case_id = str(
            queued.get("case_id")
            or f"CASE-{txid}"
        )

        if case_id in self.processed_case_ids:
            return None

        evidence = self.build_evidence(queued)

        deterministic = self.deterministic_sar_draft(evidence)
        llm_draft = self.llm_sar_draft(evidence)
        final_draft = llm_draft or deterministic

        severity = {
            "FLAG": "MEDIUM",
            "HOLD": "HIGH",
            "DECLINE": "CRITICAL",
        }.get(decision.get("action"), "MEDIUM")

        case = {
            "case_id": case_id,
            "transaction_id": txid,
            "status": "OPEN",
            "severity": severity,
            "machine_action": decision.get("action"),
            "created_at": now_iso(),
            "evidence": evidence,
            "investigation_summary": self.grounded_summary(evidence),
            "sar_draft_source": "llm" if llm_draft else "deterministic",
            "human_review_required": True,
        }

        notification = {
            "case_id": case_id,
            "transaction_id": txid,
            "severity": severity,
            "action": decision.get("action"),
            "risk": decision.get("composite_risk"),
            "reason_codes": decision.get("reason_codes", []),
            "message": (
                f"{severity} fraud case {case_id}: "
                f"{decision.get('action')} on {txid}"
            ),
            "created_at": now_iso(),
        }

        sar = {
            "case_id": case_id,
            "transaction_id": txid,
            "draft": final_draft,
            "source": "llm" if llm_draft else "deterministic",
            "human_review_required": True,
            "created_at": now_iso(),
        }

        append_jsonl(CASES_PATH, case)
        append_jsonl(NOTIFICATIONS_PATH, notification)
        append_jsonl(SAR_DRAFTS_PATH, sar)

        self.processed_case_ids.add(case_id)

        return {
            "case_id": case_id,
            "transaction_id": txid,
            "severity": severity,
            "draft_source": sar["source"],
        }


def process_existing(agent: CaseAgent) -> None:
    processed = 0

    for item in iter_jsonl(CASE_QUEUE_PATH) or []:
        result = agent.process_queue_item(item)
        if result:
            processed += 1
            print(
                f"{result['case_id']} "
                f"{result['severity']} "
                f"source={result['draft_source']}"
            )

    print(f"Processed {processed} new case(s).")


def stream_cases(agent: CaseAgent, poll: float = 0.25) -> None:
    print("Async case agent running. Ctrl+C to stop.")
    print(f"queue         <- {CASE_QUEUE_PATH}")
    print(f"cases         -> {CASES_PATH}")
    print(f"notifications -> {NOTIFICATIONS_PATH}")
    print(f"SAR drafts    -> {SAR_DRAFTS_PATH}")

    # Replay from beginning and rely on case-id idempotency.
    pos = 0

    try:
        while True:
            rows, pos = tail_jsonl(CASE_QUEUE_PATH, pos)

            for row in rows:
                result = agent.process_queue_item(row)
                if result:
                    print(
                        f"{result['case_id']} "
                        f"{result['severity']} "
                        f"source={result['draft_source']}"
                    )

            time.sleep(max(poll, 0.05))
    except KeyboardInterrupt:
        print("\nStopped case agent.")


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Async investigation and SAR-drafting agent"
    )
    p.add_argument(
        "--mode",
        choices=["batch", "stream"],
        default="stream",
    )
    p.add_argument("--poll", type=float, default=0.25)
    return p.parse_args()


if __name__ == "__main__":
    args = parse_args()

    agent = CaseAgent()

    if args.mode == "batch":
        process_existing(agent)
    else:
        stream_cases(agent, poll=args.poll)
