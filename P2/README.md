# Fraud Engine MVP

A minimal end-to-end streaming fraud detection system built to match the project architecture while staying easy to run, debug, and deploy.

The implementation keeps the hot path simple:

```text
Transaction stream
    ↓
Pathway / local streaming ingestion
    ↓
State + feature engineering
    ↓
Screening + deterministic rules
    ↓
Half-Space Trees anomaly score
    ↓
LightGBM fraud probability
    ↓
Risk fusion
    ↓
ALLOW / FLAG / HOLD / DECLINE
    ↓
Delayed labels
    ↓
Online update + periodic retraining
```

The LLM / investigation layer is intentionally not in the transaction decision path.

---

## Project Structure

```text
fraud-engine/
│
├── app.py
├── models.py
├── simulate.py
├── case_agent.py
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
│
├── data/
│   ├── transactions.jsonl
│   ├── labels.jsonl
│   ├── profiles.json
│   └── screening.json
│
└── state/
    ├── decisions.jsonl
    ├── predictions.jsonl
    ├── labeled_examples.jsonl
    ├── case_queue.jsonl
    ├── cases.jsonl
    ├── analyst_notifications.jsonl
    ├── sar_drafts.jsonl
    ├── online.pkl
    ├── lightgbm.txt
    └── metrics.json
```

`data/` and `state/` are generated at runtime.

---

## Main Components

### `simulate.py`

Generates a realistic synthetic transaction stream.

Scenarios include:

- normal transactions
- huge international transfers
- new-device transactions
- velocity bursts
- blacklisted counterparties
- sanctions hits
- legitimate new beneficiaries

It also emits delayed fraud / legitimate labels so the feedback loop can be demonstrated.

---

### `models.py`

Contains the ML layer:

- River Half-Space Trees for online anomaly detection
- River online logistic regression updated with delayed `learn_one(X, y)` labels
- LightGBM for periodically retrained supervised fraud classification
- Platt-style probability calibration
- model save / load
- periodic LightGBM retraining
- online anomaly-state updates

Before the first LightGBM model is trained, a deterministic cold-start probability is used so the full pipeline can still run end to end.

---

### `app.py`

Contains most of the system logic:

- streaming transaction ingestion
- customer state
- rolling 1-minute / 5-minute / 1-hour windows
- amount and velocity features
- graph-style relationship counters
- sanctions / blacklist screening
- deterministic rules
- model inference
- risk fusion
- machine-only decision gate
- prediction persistence
- delayed-label feedback
- periodic retraining
- latency metrics
- optional Pathway streaming mode

This file is intentionally large to keep the project easy to finish and deploy.

---

### `case_agent.py`

Implements the asynchronous investigation layer from the architecture.

It is intentionally outside the transaction hot path.

```text
FLAG / HOLD / DECLINE
        ↓
state/case_queue.jsonl
        ↓
case_agent.py
        ↓
evidence gathering
        ↓
analyst notification
        ↓
grounded investigation summary
        ↓
SAR-style draft
        ↓
human review
```

The agent never changes the machine transaction action.

By default it produces a deterministic evidence-grounded draft. An optional
OpenAI-compatible chat endpoint can be configured through:

```text
CASE_LLM_URL
CASE_LLM_MODEL
CASE_LLM_API_KEY
```

If the endpoint is unavailable, the case agent automatically falls back to the
deterministic grounded draft.

---

# Installation

Python 3.11+ is recommended.

**Pathway platform note:** Pathway currently runs on Linux and macOS. On native Windows, use WSL2, Docker, or a Linux VM for `--mode pathway`. The local `batch` / `stream` logic itself is ordinary Python, but installing the full `requirements.txt` natively on Windows may fail because of Pathway.

Create an environment:

```bash
python -m venv .venv
```

Activate it.

Windows:

```bash
.venv\Scripts\activate
```

Linux / macOS:

```bash
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

---

# Quick Start

## 1. Generate a finite demo dataset

```bash
python simulate.py --mode batch --count 500 --fraud-rate 0.12
```

This creates:

```text
data/transactions.jsonl
data/labels.jsonl
data/profiles.json
data/screening.json
```

---

## 2. Run the complete pipeline in batch mode

```bash
python app.py --mode batch
```

The engine will process the transactions and write decisions to:

```text
state/decisions.jsonl
```

Each decision contains:

```json
{
  "transaction_id": "TX00000123",
  "anomaly_score": 0.84,
  "raw_fraud_probability": 0.79,
  "fraud_probability": 0.75,
  "rule_risk": 0.55,
  "graph_risk": 0.20,
  "composite_risk": 0.69,
  "action": "HOLD",
  "reason_codes": [
    "AMOUNT_EXTREME",
    "NEW_DEVICE",
    "NEW_BENEFICIARY"
  ],
  "latency_ms": 7.42,
  "model_version": "cold-start-v1"
}
```

---

# Live Streaming Demo

Open two terminals.

## Terminal 1 — generate live events

```bash
python simulate.py --mode stream --interval 0.5 --fraud-rate 0.12 --reset
```

## Terminal 2 — score them continuously

```bash
python app.py --mode stream
```

The second process tails the transaction and label files, scores transactions, applies delayed labels, updates online state, and periodically retrains LightGBM.

## Terminal 3 — asynchronous investigation

```bash
python case_agent.py --mode stream
```

Only `FLAG`, `HOLD`, and `DECLINE` decisions are queued for investigation.
Normal `ALLOW` traffic never waits for the case agent or an LLM.

Case artifacts are written to:

```text
state/cases.jsonl
state/analyst_notifications.jsonl
state/sar_drafts.jsonl
```

---

# Pathway Streaming Mode

The project also includes a Pathway-backed ingestion mode.

First start the simulator:

```bash
python simulate.py --mode stream --interval 0.5 --reset
```

Then run:

```bash
python app.py --mode pathway
```

Pathway reads the append-only JSONL transaction stream and sends each transaction through the same `FraudEngine`.

Pathway output is written to:

```text
state/pathway_decisions.jsonl
```

The Pathway process also watches `data/labels.jsonl`, so delayed fraud / legitimate outcomes are applied inside the same running engine and can update the supervised River learner and trigger periodic LightGBM retraining.

Feedback events are written to:

```text
state/pathway_feedback.jsonl
```

`python app.py --mode labels` remains available as a recovery / replay utility when you want to re-apply labels outside the long-running Pathway process.

---

# Fraud Decision Logic

Screening policy is evaluated before normal fraud-risk policy.

## Hard screening controls

If a sanctions hit is present:

```text
DECLINE
```

If an internal blacklist hit is present:

```text
HOLD
```

These do not depend on the ML model.

---

## Fraud risk thresholds

For non-hard-block cases:

```text
composite risk < 0.45     → ALLOW
0.45 - 0.65               → FLAG
0.65 - 0.85               → HOLD
>= 0.85                   → DECLINE
```

These values are MVP defaults and can later be moved to configuration.

---

# Anomaly Feature Scaling

River Half-Space Trees assume bounded feature ranges by default. `models.py` therefore converts the anomaly-only feature view to stable `[0, 1]` values before scoring. The LightGBM model still receives the richer raw engineered features.

---

# Risk Fusion

The current MVP uses:

```text
composite risk =
    0.55 × calibrated fraud probability
  + 0.20 × anomaly score
  + 0.20 × deterministic rule risk
  + 0.05 × graph-style risk
```

If a sanctions / blacklist hard control is triggered, the score is forced to the maximum risk path.

This fusion is deliberately simple and easy to explain.

A future version can replace fixed weights with an online logistic fusion model.

---

# Features

The supervised model uses a compact numeric feature vector.

Examples:

```text
Transaction
- log_amount
- hour_sin / hour_cos
- international flag

Behavior
- amount z-score
- amount vs historical mean
- new device
- new country
- new beneficiary
- seconds since previous transaction

Velocity
- transaction count in 1 minute
- transaction count in 5 minutes
- transaction count in 1 hour
- amount transferred in 5 minutes
- amount transferred in 1 hour

Flow
- inflow
- outflow
- inflow / outflow ratio

Graph-style state
- unique senders to receiver
- unique receivers from sender
- shared device count
- rapid cycle indicator

Screening
- sender sanctioned
- receiver sanctioned
- sender blacklisted
- receiver blacklisted

Rules
- velocity-rule hit
- amount-rule hit
- geography-rule hit
- screening-rule hit
```

---

# Graph-Style State

No graph database is required for the MVP.

The engine keeps lightweight in-memory relationships:

```text
sender → receivers
receiver → senders
device → accounts
recent sender → receiver edges
```

This produces features such as:

```text
receiver_unique_senders
sender_unique_receivers
shared_device_count
rapid_cycle_flag
graph_risk
```

A future GraphSAGE / GAT subsystem can be added asynchronously without changing the hot transaction path.

---

# Delayed Feedback

Predictions are stored in:

```text
state/predictions.jsonl
```

When a delayed outcome appears in:

```text
data/labels.jsonl
```

the engine joins the label to the stored transaction by `transaction_id`.

The result is written to:

```text
state/labeled_examples.jsonl
```

This provides the training history for periodic LightGBM retraining.

---

# Periodic Retraining

After enough new labels are collected:

```text
historical labeled feature rows
    ↓
time-ordered train / validation split
    ↓
LightGBM retraining
    ↓
probability calibration
    ↓
new model promotion
```

The promoted LightGBM model is persisted in:

```text
state/lightgbm.txt
```

River anomaly state, the supervised online challenger, and calibration state are persisted in:

```text
state/online.pkl
```

---

# Observability

The engine records latency for each decision.

Runtime metrics are written to:

```text
state/metrics.json
```

Metrics include:

```text
decision count
label count
action counts
mean latency
P50 latency
P95 latency
P99 latency
model readiness
number of labeled examples
```

---

# Resetting Runtime Outputs

To clear decision / feedback outputs while preserving the learned model:

```bash
python app.py --mode batch --reset-output
```

For a completely fresh model, also remove:

```text
state/online.pkl
state/lightgbm.txt
```

---

# Recommended Demo Flow

A simple competition demo can be:

1. Start with normal customer traffic.
2. Show mostly `ALLOW` decisions.
3. Introduce a large transfer to a new beneficiary from a new device and country.
4. Show anomaly score, fraud probability, rule risk and composite risk rise.
5. Show `FLAG`, `HOLD`, or `DECLINE`.
6. Show the reason codes.
7. Later release the fraud label.
8. Show the feedback loop updating the model.
9. Show P50 / P95 / P99 decision latency.
10. Show that normal transactions never wait for an LLM.

---

# Next Extensions

Once the MVP is stable, the architecture can be expanded with:

- real Kafka / socket feeds
- live sanctions feeds
- fuzzy entity resolution
- LightGBM entity-match classifier
- learned risk-fusion model / online-model promotion policy
- learned risk-fusion model
- stronger graph features
- asynchronous GraphSAGE / GAT embeddings
- FastAPI decision endpoint
- dashboard
- live RAG over policy / sanctions evidence
- LLM-assisted analyst case summary / SAR drafting
- champion / challenger model registry
- structured configuration for thresholds and model weights

The current version intentionally avoids these until the complete core system is working end to end.

---

# Async Investigation Layer

The transaction decision remains machine-only:

```text
transaction
    ↓
screening + fraud models + policy
    ↓
ALLOW / FLAG / HOLD / DECLINE
```

For non-ALLOW outcomes only:

```text
decision
    ↓
case queue
    ↓
async evidence gathering
    ↓
analyst notification
    ↓
grounded case summary / SAR-style draft
    ↓
human review
```

The case agent currently gathers:

- original transaction facts
- machine action
- calibrated fraud probability
- online River probability
- anomaly score
- rule risk
- graph risk
- reason codes
- sender / receiver screening state
- compact customer profile context
- recent sender activity
- recent receiver activity
- model version

The LLM, when configured, receives only this structured evidence and is instructed
not to invent missing facts. Its output is always marked as a draft requiring human
review.

## Batch case generation

After a batch fraud run:

```bash
python case_agent.py --mode batch
```

## Live case generation

For the full live demo:

```bash
# terminal 1
python simulate.py --mode stream --interval 0.5 --reset

# terminal 2
python app.py --mode stream

# terminal 3
python case_agent.py --mode stream
```

This preserves the architecture requirement that investigation and SAR drafting are
asynchronous and never block sub-second transaction decisions.
