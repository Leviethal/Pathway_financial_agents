# P3 — Real-Time Fraud Shield

## Financial Agents that Work with Real-Time Insights

A Pathway-based real-time fraud monitoring and instant-response system for cards, transfers, and crypto transactions.

The system is designed around one core principle:

> **Every transaction should be evaluated using the freshest available transaction, screening, behavioral, graph, and risk information, with the machine decision made in the sub-second hot path.**

The architecture is designed specifically for the P3 fraud-monitoring use case and must remain independent of the architecture used by the reference `fraud_detection_pathway` repository.

---

# 1. Problem

Financial transactions arrive continuously through channels such as:

- Cards
- Bank transfers
- UPI
- Crypto
- Other digital payment channels

A fraud system cannot rely only on batch processing because fraudulent behavior can develop over a sequence of transactions.

The system therefore needs to:

1. ingest transactions continuously;
2. enrich them with current customer, merchant, geographic, device, and IP information;
3. screen entities against live sanctions, blacklist, watchlist, and consortium feeds;
4. calculate behavioral features over recent event-time windows;
5. detect graph-style relationships between accounts and entities;
6. perform statistical anomaly detection;
7. classify fraud probability;
8. calibrate the probability;
9. combine model, anomaly, rule, and graph risks;
10. make a deterministic machine decision;
11. execute the action immediately;
12. asynchronously investigate suspicious transactions;
13. incorporate validated outcomes into future model updates.

The transaction decision must not wait for an LLM or human analyst.

---

# 2. Core Architecture

```text
                    ┌──────────────────────────────────┐
                    │         LIVE INPUTS               │
                    │                                  │
                    │ Transactions                     │
                    │ Cards / Transfers / Crypto       │
                    │                                  │
                    │ Screening Feeds                  │
                    │ Sanctions / Blacklists           │
                    │ Internal Watchlists               │
                    │ Consortium Pattern Feeds         │
                    └────────────────┬─────────────────┘
                                     │
                                     ▼
                    ┌──────────────────────────────────┐
                    │       PATHWAY STREAMING ENGINE    │
                    │                                  │
                    │ Connectors                       │
                    │ Streaming Tables                 │
                    │ Event-Time Processing             │
                    │ Incremental Transforms           │
                    │ Incremental Joins                 │
                    └────────────────┬─────────────────┘
                                     │
                ┌────────────────────┴────────────────────┐
                │                                         │
                ▼                                         ▼
     ┌──────────────────────┐                 ┌──────────────────────┐
     │ IN-MEMORY ENRICHMENT │                 │ LIVE SCREENING       │
     │                      │                 │                      │
     │ Customer Profile     │                 │ Watchlist Index       │
     │ Merchant State       │                 │ Screening State       │
     │ Geo State            │                 │ Entity Resolution     │
     │ Device State         │                 │ Sanctions              │
     │ IP State             │                 │ Blacklists             │
     └──────────┬───────────┘                 └──────────┬───────────┘
                │                                        │
                └────────────────┬───────────────────────┘
                                 │
                                 ▼
                    ┌──────────────────────────────────┐
                    │     O(1) HOT-PATH SCREENING      │
                    │                                  │
                    │ sender_account_id                │
                    │          +                       │
                    │ receiver_account_id              │
                    │          ↓                       │
                    │ current screening state           │
                    └────────────────┬─────────────────┘
                                     │
                          ┌──────────┴──────────┐
                          │                     │
                         YES                   NO
                          │                     │
                          ▼                     ▼
                 BLOCK / HOLD             Continue
                 immediately                  │
                                             ▼
                              ┌────────────────────────────┐
                              │ STREAMING STATE + FEATURES │
                              │                            │
                              │ 5-minute windows           │
                              │ Velocity                   │
                              │ Aggregations               │
                              │ Amount features            │
                              │ Geography                  │
                              │ Sequence features          │
                              │ Graph-style relationships  │
                              └─────────────┬──────────────┘
                                            │
                                            ▼
                              ┌────────────────────────────┐
                              │ REAL-TIME FRAUD MODELING   │
                              │                            │
                              │ Half-Space Trees           │
                              │        ↓                   │
                              │ anomaly_score              │
                              │        ↓                   │
                              │ LightGBM                   │
                              │        ↓                   │
                              │ raw P(fraud)              │
                              │        ↓                   │
                              │ Calibration                │
                              │        ↓                   │
                              │ calibrated P(fraud)        │
                              └─────────────┬──────────────┘
                                            │
                    ┌───────────────────────┼─────────────────────┐
                    │                       │                     │
                    ▼                       ▼                     ▼
               MODEL RISK             RULE RISK             GRAPH RISK
                    │                       │                     │
                    └───────────────────────┼─────────────────────┘
                                            │
                                            ▼
                              ┌────────────────────────────┐
                              │       RISK FUSION          │
                              │                            │
                              │ calibrated fraud           │
                              │ + anomaly risk             │
                              │ + deterministic rules      │
                              │ + graph / velocity risk   │
                              └─────────────┬──────────────┘
                                            │
                                            ▼
                              ┌────────────────────────────┐
                              │ MACHINE DECISION GATE      │
                              │                            │
                              │ Screening policy first     │
                              │ Fraud risk policy second   │
                              └─────────────┬──────────────┘
                                            │
                                            ▼
                    ┌───────────────────────────────────────┐
                    │       SUB-SECOND RESPONSE             │
                    │                                       │
                    │ ALLOW                                 │
                    │ FLAG                                  │
                    │ HOLD                                  │
                    │ DECLINE                               │
                    │ LOCK                                  │
                    │                                       │
                    │ Reason codes                           │
                    │ Scores                                 │
                    │ Evidence                               │
                    └────────────────┬──────────────────────┘
                                     │
                    ┌────────────────┴─────────────────┐
                    │                                  │
                    ▼                                  ▼
        ┌──────────────────────┐          ┌──────────────────────────┐
        │ OBSERVABILITY        │          │ ASYNC INVESTIGATION      │
        │                      │          │                          │
        │ Metrics              │          │ Analyst notification     │
        │ Logs                 │          │ Investigation case       │
        │ Traces               │          │ Evidence collection      │
        │ Latency              │          │ MCP / case tools         │
        │ Audit                │          │ LLM-assisted SAR draft   │
        │ PII redaction        │          │ Human review              │
        └──────────────────────┘          └──────────────────────────┘
```

---

# 3. Architectural Rule

This project follows the architecture defined above.

The GitHub repository:

```text
https://github.com/inter-iitj/fraud_detection_pathway
```

may be consulted for general Pathway implementation knowledge, but its architecture must NOT be copied.

In particular, this project must NOT be redesigned around the reference repository's:

- ingestion architecture;
- model architecture;
- meta-model;
- Kafka/Zookeeper dependency structure;
- retraining architecture;
- output architecture;
- folder architecture.

The architecture in this README is authoritative for P3.

---

# 4. LIVE INPUTS + PATHWAY

## 4.1 Transaction Stream

The transaction stream represents continuously arriving financial transactions.

Each transaction contains:

```text
transaction_id
event_time_ms
sender_account_id
receiver_account_id
amount
currency
transaction_type
channel
merchant_id
sender_country
receiver_country
device_id
ip_address
is_fraud
```

The transaction source must support:

- cards;
- transfers;
- crypto;
- simulated live data for development/demo;
- a future real connector such as Kafka, Redpanda, HTTP, or custom Python connector.

The development system currently uses a Pathway-generated stream.

---

# 5. Live Screening Feeds

Screening data includes:

- sanctions;
- blacklists;
- internal watchlists;
- operational consortium pattern feeds.

A screening record contains information such as:

```text
account_id
party_id
entity_name
screening_status
list_type
list_version
```

Screening data must eventually be live rather than permanently static.

Updates to screening data must propagate into the active screening state.

Examples:

```text
new sanctioned entity
removed entity
changed list version
changed alias
changed screening status
new consortium pattern
```

---

# 6. In-Memory Enrichment

Transactions are enriched with the latest available state.

Enrichment sources include:

## Customer / Profile

```text
account_id
customer_id
customer_name
country
risk_level
```

## Merchant

```text
merchant_id
merchant_category
merchant_country
```

## Future enrichment state

The architecture also allows:

- device state;
- IP reputation;
- geographic state;
- customer behavioral profile;
- account age;
- historical risk state;
- channel state.

Enrichment must happen in the streaming pipeline.

---

# 7. Pathway Streaming Engine

Pathway is the central streaming computation engine.

Responsibilities include:

- input connectors;
- streaming tables;
- event-time processing;
- incremental joins;
- filtering;
- transformations;
- stateful windows;
- aggregations;
- temporal processing;
- real-time feature engineering;
- output streams;
- monitoring.

The implementation should prefer Pathway-native incremental operations rather than converting the pipeline into batch pandas processing.

Pathway supports streaming connectors, windowing, reducers, joins, and Python UDFs as part of the live data pipeline.

---

# 8. LIVE SCREENING + O(1) HOT PATH

The screening architecture has two paths.

## 8.1 Primary Hot Path

For every transaction:

```text
sender_account_id
+
receiver_account_id
        ↓
current screening state
```

The lookup must be effectively O(1) using the current indexed state.

The state should conceptually contain:

```text
account_id
party_id
screening_status
matched_entity
list_type
list_version
freshness
```

The hot path should not perform expensive fuzzy matching for every transaction.

---

# 9. Secondary Entity Resolution Path

Entity resolution is activated when:

- an identity is new;
- an identity is unresolved;
- KYC information changes;
- a watchlist changes;
- a new screening entity is introduced.

The resolution pipeline is:

```text
Exact ID
   ↓
Name
   ↓
Alias
   ↓
Phonetic match
   ↓
n-gram similarity
   ↓
Pair scoring
   ↓
LightGBM match classifier
   ↓
P(true_match)
```

The entity-resolution path is secondary and should not block normal transactions unnecessarily.

---

# 10. Live Watchlist Index

The watchlist index must maintain normalized/canonicalized identifiers.

Supported lookup strategies include:

```text
primary identifiers
exact matching
alias matching
phonetic matching
n-gram matching
```

The index should support incremental updates.

When the watchlist changes, the corresponding screening state must be refreshed.

---

# 11. Screening Decision

The screening policy is the first decision gate.

If:

```text
sanctions/blacklist hit = YES
```

then:

```text
BLOCK / HOLD
```

immediately according to the configured prohibited-match policy.

This decision:

- does not wait for LightGBM;
- does not wait for the LLM;
- does not wait for a human analyst;
- must happen in the critical transaction path.

If there is no screening hit:

```text
continue to fraud-risk evaluation
```

---

# 12. Feedback + Continuous Updates

The system has a feedback loop.

Validated outcomes may include:

```text
fraud
legitimate
confirmed screening match
confirmed false positive
analyst decision
```

Once ground truth becomes available:

```text
validated outcome
        ↓
online learning
        ↓
River learn_one(x,y)
        ↓
validated online model
```

Online learning must not interfere with the transaction hot path.

---

# 13. Model Retraining

Periodic retraining is separate from per-event online updates.

The retraining process is:

```text
historical validated data
        ↓
time-based validation
        ↓
model training
        ↓
calibration
        ↓
champion/challenger evaluation
        ↓
production version
```

Production model versions must be explicit.

A production update should conceptually contain:

```text
model version
rule version
screening index version
feature version
configuration version
```

The system should support rollback to a previous known-good version.

---

# 14. STREAMING STATE + FEATURES

The feature engine is a core component of the architecture.

It must operate incrementally.

The major feature groups are:

```text
velocity
sequence
amount
geography
graph relationships
screening indicators
```

---

# 15. Five-Minute Sliding State

The primary behavioral state uses a five-minute sliding window.

Per account/customer, calculate:

```text
transaction_count
total_amount
inflow
outflow
velocity
max_amount
unique_receivers
unique_devices
unique_ips
```

The window is based on event time.

The development implementation currently uses:

```text
duration = 5 minutes
hop = 30 seconds
```

The exact configuration should remain configurable.

---

# 16. Velocity Features

Examples:

```text
number of transactions in last 5 minutes
total exchanged amount in last 5 minutes
number of unique receivers
number of unique devices
number of unique IPs
amount velocity
transaction velocity
inflow velocity
outflow velocity
```

These features are used by:

- rules;
- anomaly detection;
- LightGBM;
- risk fusion.

---

# 17. Sequence Features

The feature engine should capture transaction sequences rather than treating every transaction independently.

Examples include:

```text
rapid repeated transfers
deposit → transfer → withdrawal
multiple transfers followed by large withdrawal
rapid account switching
burst activity
new recipient followed by high-value transaction
multiple channels used within a short period
```

Sequence features must be derived incrementally from recent event history.

---

# 18. Amount Features

Relevant amount features include:

```text
current amount
5-minute total
5-minute maximum
average amount
amount deviation
large-amount indicator
amount velocity
```

Future extensions may include:

```text
customer historical amount baseline
merchant baseline
channel baseline
country baseline
```

---

# 19. Geography Features

Geographical features include:

```text
sender_country
receiver_country
cross_border
country transition
rapid geographic changes
unusual country combinations
```

Examples:

```text
IN → AE
US → GB
IN → SG
```

The feature engine should detect unusual geographic behavior without requiring batch processing.

---

# 20. Graph-Style Link State

Transactions form a dynamic graph.

Conceptually:

```text
Account → Account
Account → Device
Account → IP
Account → Merchant
Account → Country
```

Graph-style features include:

```text
fan-in
fan-out
shared entities
shared devices
shared IPs
rapid cycles
ring indicators
```

---

# 21. Fan-Out

Fan-out measures how many distinct receivers are reached by an account in a recent window.

Example:

```text
A
├── B
├── C
├── D
├── E
└── F
```

High fan-out may indicate:

- mule behavior;
- distribution;
- automated fraud;
- suspicious account networks.

It is a risk signal, not an automatic fraud verdict.

---

# 22. Fan-In

Fan-in measures how many distinct senders transfer into an account.

Example:

```text
A ──┐
B ──┤
C ──┼──> X
D ──┤
E ──┘
```

High fan-in may indicate:

- collection accounts;
- mule accounts;
- aggregation;
- coordinated activity.

---

# 23. Shared-Entity Detection

The graph state should identify accounts sharing:

```text
device
IP
merchant
recipient
sender
other entities
```

Example:

```text
Account A ── Device D
Account B ── Device D
Account C ── Device D
```

This relationship becomes a graph-risk signal.

---

# 24. Ring Indicators

The system should support detection of patterns such as:

```text
A → B
B → C
C → D
D → A
```

or rapid cyclic movement:

```text
A → B → C → A
```

Potential ring indicators include:

- short cycle time;
- repeated transfers;
- shared devices;
- shared IPs;
- common beneficiaries;
- repeated amounts.

---

# 25. Point-in-Time Feature Correctness

A transaction at time `T` must not use future transactions.

For a five-minute historical feature window:

```text
[T - 5 minutes, T)
```

The current transaction itself must not leak into its historical behavioral feature values where the feature semantics require strictly prior events.

This prevents temporal leakage.

---

# 26. REAL-TIME FRAUD MODELING

The fraud-modeling layer contains four major components:

```text
Half-Space Trees
       ↓
anomaly_score

LightGBM
       ↓
raw P(fraud)

Calibration
       ↓
calibrated P(fraud)

Risk Fusion
       ↓
composite risk
```

---

# 27. Half-Space Trees

River Half-Space Trees are used for online statistical anomaly detection.

Input:

```text
behavioral feature vector
```

Example:

```text
transaction amount
transaction count
total amount
unique receivers
unique devices
unique IPs
fan-in
fan-out
velocity
```

Output:

```text
anomaly_score
```

The model should support incremental updates.

The online update mechanism is conceptually:

```python
model.learn_one(x)
```

The anomaly model should not block the transaction unnecessarily.

---

# 28. LightGBM Fraud Classifier

The supervised fraud model receives:

```text
x(t)
+
anomaly_score
+
graph features
+
velocity features
+
screening indicators
```

It outputs:

```text
raw P(fraud)
```

The feature vector must be explicitly versioned.

---

# 29. Probability Calibration

The raw LightGBM probability is calibrated.

Possible methods:

```text
sigmoid / Platt-style calibration
isotonic regression
```

The calibrated output is:

```text
calibrated P(fraud)
```

The calibrated probability should be used for risk thresholds rather than assuming that raw tree-model probabilities are perfectly calibrated.

---

# 30. Risk Fusion

The final fraud-risk score combines multiple signals:

```text
calibrated P(fraud)
+
anomaly risk
+
rule risk
+
graph/velocity risk
```

The exact weights must be configuration-driven rather than hard-coded throughout the codebase.

Conceptually:

```text
composite_risk =
    model_risk
    + anomaly_risk
    + rule_risk
    + graph_risk
```

with appropriate normalized weights.

---

# 31. Rule Engine

The rule engine contains deterministic controls.

Examples:

```text
high amount
high velocity
high fan-out
high fan-in
cross-border behavior
prohibited pattern
screening hit
rapid sequence
graph pattern
```

Rules should produce:

```text
rule_risk
reason_codes
```

Example:

```text
HIGH_AMOUNT
HIGH_VELOCITY
GRAPH_FANOUT
CROSS_BORDER
```

Rules are deterministic and explainable.

---

# 32. Threshold-Driven Actions

Thresholds translate risk into actions.

Conceptually:

```text
risk < threshold_1
        ↓
ALLOW

threshold_1 ≤ risk < threshold_2
        ↓
FLAG

threshold_2 ≤ risk < threshold_3
        ↓
HOLD

risk ≥ threshold_3
        ↓
DECLINE / LOCK
```

The actual thresholds must be configurable.

Screening policy takes precedence over normal fraud-risk thresholds.

---

# 33. MACHINE-ONLY DECISION GATE

The machine decision gate has two levels.

## Level 1 — Screening

```text
sanctions / blacklist prohibited match
        ↓
BLOCK / HOLD
```

## Level 2 — Fraud Risk

If screening is clear:

```text
fraud risk
+
anomaly
+
rules
+
graph
        ↓
decision
```

Possible outputs:

```text
ALLOW
FLAG
HOLD
DECLINE
LOCK
```

The transaction decision must not depend on:

- an LLM;
- an analyst;
- a SAR draft;
- asynchronous investigation.

---

# 34. Sub-Second Machine Response

The hot path must produce:

```text
decision
reason codes
risk scores
model version
rule version
screening version
evidence
transaction ID
timestamp
```

Example:

```json
{
  "transaction_id": "TX_00000123",
  "decision": "HOLD",
  "risk_score": 0.84,
  "fraud_probability": 0.78,
  "anomaly_score": 0.91,
  "screening_hit": false,
  "reason_codes": [
    "HIGH_VELOCITY",
    "GRAPH_FANOUT",
    "HIGH_AMOUNT"
  ]
}
```

---

# 35. Action Gateway

The action gateway dispatches:

```text
ALLOW
FLAG
HOLD
DECLINE
LOCK
```

to the appropriate downstream system.

For the demo this may be:

```text
CSV
API
dashboard
simulated banking gateway
```

For production this could be:

```text
banking API
payment processor
card authorization system
case management system
```

---

# 36. ASYNC INVESTIGATION

Suspicious transactions may trigger an asynchronous investigation.

The investigation path is:

```text
instant machine decision
        ↓
alert queue
        ↓
case creation
        ↓
current pipeline facts
        ↓
evidence collection
        ↓
MCP / case tools
        ↓
LLM investigation
```

This path must never block the transaction decision.

---

# 37. LLM-Assisted SAR Drafting

The LLM receives only:

```text
current pipeline facts
+
validated evidence
+
investigation context
```

The LLM must not invent:

- transactions;
- entities;
- evidence;
- dates;
- amounts;
- reasons;
- sanctions matches.

The LLM produces a draft SAR or investigation summary.

Final submission requires human review.

---

# 38. Observability

The system must expose:

## Metrics

```text
transactions/sec
processing latency
decision latency
queue latency
model latency
screening latency
feature latency
error rate
```

## Fraud metrics

```text
fraud precision
fraud recall
false-positive rate
false-negative rate
alert rate
screening hit rate
```

## Streaming metrics

```text
input lag
event-time lag
late events
window state size
connector health
```

## Model metrics

```text
model version
feature version
calibration version
anomaly score distribution
fraud probability distribution
```

---

# 39. Auditability

Every decision should be traceable.

Audit information should include:

```text
transaction ID
decision
timestamp
model version
rule version
screening version
feature values
risk components
reason codes
action taken
```

---

# 40. PII Protection

Sensitive data must be protected.

Requirements:

- redact unnecessary PII from logs;
- avoid logging raw personal information;
- control access to customer information;
- separate operational logs from sensitive data;
- maintain an auditable access path.

---

# 41. Failure Handling

The system must explicitly handle:

```text
late events
duplicate events
missing enrichment
screening feed timeout
model failure
connector failure
output failure
LLM failure
case-system failure
```

The transaction hot path must have deterministic fallback behavior.

The LLM/investigation system must never become a single point of failure for transaction authorization.

---

# 42. Late Events

Event-time processing must support late data.

The implementation should use appropriate Pathway temporal behavior/cutoffs.

Late events should:

- update the appropriate state when possible;
- not corrupt current decisions;
- be observable;
- be tested explicitly.

---

# 43. Testing

The project must include tests for:

## Functional

```text
normal transaction
high-value transaction
high-velocity transaction
sanctions hit
blacklist hit
fan-out pattern
fan-in pattern
cross-border transaction
shared-device pattern
ring pattern
```

## Streaming

```text
late event
out-of-order event
duplicate event
missing enrichment
watchlist update
profile update
```

## ML

```text
anomaly scoring
fraud probability
calibration
risk fusion
threshold decisions
```

## Reliability

```text
model unavailable
screening unavailable
output unavailable
connector failure
```

## Performance

```text
sub-second hot path
sustained event throughput
increasing stream volume
```

---

# 44. Current Development Architecture

The current P3 project is organized approximately as:

```text
P3/
│
├── data/
│   └── reference/
│       ├── profiles.csv
│       ├── merchants.csv
│       └── screening.csv
│
├── models/
│   ├── lightgbm_fraud.txt
│   └── calibrator.joblib
│
├── output/
│
├── scripts/
│   └── create_reference_data.py
│
├── src/
│   ├── schemas.py
│   │
│   ├── ingestion/
│   │   └── transactions.py
│   │
│   ├── enrichment/
│   │   └── enrichment.py
│   │
│   ├── screening/
│   │   ├── hot_path.py
│   │   └── entity_resolution.py
│   │
│   ├── features/
│   │   ├── windows.py
│   │   └── graph.py
│   │
│   ├── models/
│   │   ├── anomaly.py
│   │   ├── train.py
│   │   └── fraud_model.py
│   │
│   ├── decision/
│   │   ├── rules.py
│   │   ├── risk_fusion.py
│   │   └── decision_engine.py
│   │
│   └── pipeline.py
│
├── requirements.txt
└── README.md
```

The final implementation may introduce additional modules, but only when they correspond to the architecture described in this README.

---

# 45. Important Separation of Concerns

The following components must remain conceptually separate:

```text
Screening
    ≠
Fraud classification

Anomaly detection
    ≠
Fraud classification

Rules
    ≠
Machine learning

Risk fusion
    ≠
Decision gateway

Instant decision
    ≠
Async investigation

LLM investigation
    ≠
Transaction authorization
```

This separation is fundamental to the architecture.

---

# 46. Model Training

The development baseline may use synthetic data to validate pipeline wiring.

However, synthetic labels are NOT considered a final fraud model.

The final system should support training on historical/replayed fraud data.

Training must use time-aware validation.

Conceptually:

```text
past
 │
 ├── training
 │
 └── validation
        ↓
 calibration
        ↓
 champion / challenger
        ↓
 production
```

Randomly mixing future data into training is not acceptable for final evaluation.

---

# 47. Champion / Challenger

The production model should support:

```text
Champion
    ↓
current production model

Challenger
    ↓
new candidate model
```

The challenger is evaluated before production promotion.

Promotion should be versioned and reversible.

---

# 48. Configuration

Do not hard-code operational thresholds throughout the source code.

Configuration should include:

```text
window duration
window hop
anomaly model parameters
fraud threshold
flag threshold
hold threshold
decline threshold
lock threshold
risk fusion weights
screening policy
late-event cutoff
connector rate
model versions
rule versions
```

---

# 49. Demo Stream

The development stream should intentionally generate different behaviors.

Normal behavior:

```text
small/moderate transactions
normal frequency
normal device usage
normal graph behavior
```

Suspicious behavior:

```text
large transactions
high velocity
many receivers
many senders
shared device
shared IP
cross-border activity
repeated patterns
ring-like behavior
```

This allows the complete pipeline to demonstrate meaningful decisions.

---

# 50. Expected End-to-End Flow

For a normal transaction:

```text
transaction
    ↓
enrichment
    ↓
screening clear
    ↓
features
    ↓
anomaly
    ↓
fraud probability
    ↓
calibration
    ↓
risk fusion
    ↓
ALLOW
```

For suspicious fraud behavior:

```text
transaction
    ↓
enrichment
    ↓
screening clear
    ↓
high velocity
    ↓
graph anomaly
    ↓
Half-Space Trees
    ↓
LightGBM
    ↓
high calibrated probability
    ↓
risk fusion
    ↓
HOLD / DECLINE / LOCK
    ↓
async investigation
```

For a prohibited screening match:

```text
transaction
    ↓
O(1) screening lookup
    ↓
sanctions / blacklist hit
    ↓
BLOCK / HOLD
```

No ML or LLM is required for that critical decision.

---

# 51. Performance Goal

The critical transaction path is designed for sub-second processing.

The performance target applies to:

```text
ingestion
+
enrichment
+
screening
+
feature lookup/state
+
anomaly score
+
fraud model
+
calibration
+
rules
+
risk fusion
+
decision
+
action dispatch
```

The asynchronous investigation path is excluded from the critical latency budget.

---

# 52. Definition of Done

P3 is considered end-to-end complete when:

- [ ] live transactions continuously enter Pathway;
- [ ] profiles are dynamically available for all demo accounts;
- [ ] merchants are dynamically available;
- [ ] screening state is available;
- [ ] O(1) hot-path screening works;
- [ ] screening hits immediately trigger configured block/hold action;
- [ ] entity resolution works on new/unresolved identities;
- [ ] watchlist updates propagate;
- [ ] five-minute behavioral windows work;
- [ ] velocity features work;
- [ ] amount features work;
- [ ] geography features work;
- [ ] sequence features work;
- [ ] fan-in works;
- [ ] fan-out works;
- [ ] shared entities work;
- [ ] graph/ring indicators work;
- [ ] temporal leakage is prevented;
- [ ] Half-Space Trees score transactions;
- [ ] Half-Space Trees update incrementally;
- [ ] LightGBM produces fraud probability;
- [ ] probability calibration works;
- [ ] rules produce deterministic risk;
- [ ] risk fusion works;
- [ ] thresholds produce decisions;
- [ ] ALLOW/FLAG/HOLD/DECLINE/LOCK actions work;
- [ ] reason codes are generated;
- [ ] evidence is attached;
- [ ] model/rule/screening versions are recorded;
- [ ] validated outcomes can update the online model;
- [ ] periodic retraining is supported;
- [ ] champion/challenger structure exists;
- [ ] observability is available;
- [ ] PII is appropriately redacted;
- [ ] failure scenarios are tested;
- [ ] asynchronous analyst notification works;
- [ ] asynchronous investigation works;
- [ ] LLM SAR drafting is grounded in pipeline evidence;
- [ ] human review is required before final SAR submission;
- [ ] the hot path does not depend on the LLM;
- [ ] tests pass;
- [ ] the complete demo runs from a documented command;
- [ ] no component silently falls back to batch processing;
- [ ] the implementation follows this architecture rather than the reference repository architecture.

---

# 53. Final Architectural Principle

The system should be understood as:

```text
PATHWAY
    =
real-time state + incremental computation

SCREENING
    =
deterministic prohibited-entity protection

FEATURE ENGINE
    =
behavior + velocity + sequence + geography + graph

HALF-SPACE TREES
    =
online statistical anomaly detection

LIGHTGBM
    =
supervised fraud classification

CALIBRATION
    =
meaningful fraud probability

RULE ENGINE
    =
deterministic explainable controls

RISK FUSION
    =
combined risk signal

DECISION GATE
    =
machine authorization policy

ACTION GATEWAY
    =
instant operational response

LLM
    =
asynchronous investigation and SAR assistance

HUMAN
    =
oversight, validation, and final SAR review
```

The LLM is therefore an **investigation assistant**, not the transaction decision-maker.

The machine decision is deterministic, fast, auditable, and independent of the asynchronous investigation path.

# 54. Run and Test the Demo

Run the commands from the `P3` directory. Pathway requires a supported Linux
runtime; on Windows use WSL 2 or Docker Desktop with its Linux engine. Detailed
startup and recovery instructions are in [`docs/runbook.md`](docs/runbook.md).

For a local Linux or WSL 2 run:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python scripts/create_reference_data.py
python -m scripts.train_models
python -m scripts.generate_data --rows 1000
TRANSACTION_SOURCE=data/streams/transactions python -m src.pipeline
```

Stop the pipeline with Ctrl+C. It writes decisions and feature snapshots under
`output/`. To run checks in a second shell from `P3`:

While it is running, generate another uniquely named batch with
`python -m scripts.generate_data --rows 100` to check that the stream updates.

```bash
python -m compileall -q src scripts
python -m pytest -q
```

For Docker Desktop, copy `.env.example` to `.env`, generate the input batch with
`python -m scripts.generate_data --rows 1000`, then run `docker compose up --build`.
Use `docker compose down` to stop and remove the container.
