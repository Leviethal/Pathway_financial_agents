# Selective Adaptive Streaming Intelligence

## Real-Time Financial Signal Detection, Hypothesis Generation & Selective Online Learning

> **Core principle:**  
> **Predict continuously. Learn selectively. Interpret asynchronously.**

This project implements a low-latency financial intelligence system using **Pathway as the streaming backbone**.

The architecture is designed around three independent paths:

1. **⚡ Hot Path** — real-time feature computation → ML inference → risk checks → hypothesis/alert
2. **🧠 Async Intelligence Path** — news/filings/transcripts → LLM/NLP → structured events → streaming feature state
3. **🔄 Learning Path** — prediction → delayed ground truth → error/drift evaluation → selective incremental update

The critical path must remain free of blocking LLM calls, full model retraining, expensive database queries, and unnecessary recomputation.

---

# 1. Problem

Financial signals change continuously.

A system that repeatedly:

- receives market/news events,
- recomputes historical features,
- calls an LLM,
- retrains an ML model,
- waits for future labels,
- and then produces a decision

will not reliably satisfy a sub-second requirement.

Instead, this system separates **inference**, **semantic interpretation**, and **model learning**.

The system should be able to:

```text
Event arrives
     ↓
Update streaming state
     ↓
Generate features
     ↓
Run lightweight ML model
     ↓
Apply risk constraints
     ↓
Generate signal / hypothesis / alert
```

without waiting for expensive operations.

When the actual future outcome becomes available:

```text
Prediction C
     ↓
Ground truth B arrives
     ↓
Calculate error
     ↓
Update gate
     ↓
     ├── prediction sufficiently accurate → SKIP update
     │
     └── prediction materially wrong → INCREMENTAL UPDATE
```

---

# 2. Architecture

```text
                         ┌──────────────────────────┐
                         │     LIVE DATA SOURCES    │
                         │                          │
                         │ Market │ News │ Filings  │
                         │ Social │ RSS  │ Earnings │
                         └────────────┬─────────────┘
                                      │
                                      ▼
                         ┌──────────────────────────┐
                         │   PATHWAY STREAM ENGINE  │
                         │                          │
                         │ Event-time processing    │
                         │ Windows                  │
                         │ Aggregations             │
                         │ Joins                    │
                         │ Stateful features        │
                         └────────────┬─────────────┘
                                      │
                                      ▼
                         ┌──────────────────────────┐
                         │      FEATURE STATE       │
                         │                          │
                         │ Price / Volume           │
                         │ Momentum / Volatility    │
                         │ Sentiment / Anomaly      │
                         │ Event signals            │
                         └────────────┬─────────────┘
                                      │
                         ┌────────────┴────────────┐
                         │                         │
                         ▼                         ▼
                ┌─────────────────┐       ┌──────────────────┐
                │    HOT PATH     │       │ ASYNC KNOWLEDGE  │
                │   < 1 SECOND    │       │      PATH        │
                └────────┬────────┘       └────────┬─────────┘
                         │                         │
                         ▼                         ▼
                ┌─────────────────┐       ┌──────────────────┐
                │ Fast ML Model   │       │ LLM / NLP        │
                │ XGBoost/etc.    │       │                  │
                └────────┬────────┘       └────────┬─────────┘
                         │                         │
                         ▼                         ▼
                ┌─────────────────┐       ┌──────────────────┐
                │ Prediction +    │       │ Event Extraction │
                │ Confidence      │       │ / Knowledge      │
                └────────┬────────┘       └────────┬─────────┘
                         │                         │
                         ▼                         │
                ┌─────────────────┐                │
                │ Risk / Constraint│               │
                │ Engine           │               │
                └────────┬────────┘                │
                         │                         │
                         ▼                         │
                ┌─────────────────┐                │
                │ Hypothesis       │◄──────────────┘
                │ Ranking          │
                └────────┬────────┘
                         │
                         ▼
                ┌─────────────────┐
                │ Alert / Trade   │
                │ Proposal        │
                └────────┬────────┘
                         │
                         ▼
                ┌─────────────────┐
                │ Prediction      │
                │ Ledger          │
                └────────┬────────┘
                         │
                         │ delayed outcome
                         ▼
                ┌─────────────────┐
                │ Ground Truth B  │
                └────────┬────────┘
                         │
                         ▼
                ┌─────────────────┐
                │ Error / Drift   │
                │ Evaluation      │
                └────────┬────────┘
                         │
                         ▼
                  ┌───────────────┐
                  │  UPDATE GATE  │
                  └───────┬───────┘
                          │
                  ┌───────┴────────┐
                  │                │
                 NO               YES
                  │                │
                  ▼                ▼
            ┌──────────┐    ┌──────────────┐
            │Skip      │    │ Incremental  │
            │Update    │    │ Model Update │
            └────┬─────┘    └──────┬───────┘
                 │                 │
                 └────────┬────────┘
                          ▼
                   Updated Model
```

---

# 3. Most important performance rule

## Never block the hot path.

The hot path is:

```text
Event
 ↓
Pathway state update
 ↓
Feature generation
 ↓
Fast ML inference
 ↓
Risk checks
 ↓
Signal / hypothesis
```

Nothing expensive should be inserted here.

### Do NOT do this

```text
Event
 ↓
LLM
 ↓
Database query
 ↓
Retrain model
 ↓
ML
 ↓
Decision
```

### Do this

```text
Event
 ↓
Pathway
 ↓
Features
 ↓
Fast ML
 ↓
Decision
```

while:

```text
LLM
model updates
analytics
logging
evaluation
```

run asynchronously.

---

# 4. Recommended technology stack

## Streaming

**Pathway**

Responsibilities:

- event ingestion
- event-time processing
- windows
- aggregations
- joins
- stateful transformations
- streaming feature generation

---

## Machine Learning

Start with:

- XGBoost or LightGBM
- optionally a small neural network

Avoid large deep-learning models in the hot path unless there is a demonstrated need.

Example:

```text
100+ streaming features
        ↓
XGBoost
        ↓
P(up) = 0.84
```

---

## LLM

Use the LLM only for semantic tasks:

- filing interpretation
- earnings transcript extraction
- news understanding
- event classification
- semantic hypothesis generation
- explanation

Do not call the LLM for every market tick.

---

## API

Use:

```text
FastAPI
```

for:

- health endpoints
- metrics
- model information
- configuration
- alerts
- historical results

---

## Frontend

Use:

```text
React + Vite
```

for:

- live signals
- latency
- model confidence
- detected anomalies
- hypotheses
- model version
- prediction accuracy
- system health

The frontend should receive updates using a streaming mechanism such as WebSocket/SSE rather than repeatedly polling the backend.

---

# 5. Project structure

Use the following structure:

```text
financial-intelligence/
│
├── backend/
│   │
│   ├── app/
│   │   ├── main.py
│   │   │
│   │   ├── config/
│   │   │   ├── settings.py
│   │   │   └── thresholds.py
│   │   │
│   │   ├── ingestion/
│   │   │   ├── market.py
│   │   │   ├── news.py
│   │   │   ├── filings.py
│   │   │   └── simulator.py
│   │   │
│   │   ├── streaming/
│   │   │   ├── pipeline.py
│   │   │   ├── windows.py
│   │   │   ├── aggregations.py
│   │   │   └── joins.py
│   │   │
│   │   ├── features/
│   │   │   ├── price.py
│   │   │   ├── volume.py
│   │   │   ├── volatility.py
│   │   │   ├── momentum.py
│   │   │   ├── sentiment.py
│   │   │   └── anomaly.py
│   │   │
│   │   ├── models/
│   │   │   ├── inference.py
│   │   │   ├── trainer.py
│   │   │   ├── online_update.py
│   │   │   ├── registry.py
│   │   │   └── model_loader.py
│   │   │
│   │   ├── risk/
│   │   │   ├── engine.py
│   │   │   ├── limits.py
│   │   │   └── constraints.py
│   │   │
│   │   ├── hypotheses/
│   │   │   ├── generator.py
│   │   │   └── ranker.py
│   │   │
│   │   ├── learning/
│   │   │   ├── prediction_ledger.py
│   │   │   ├── outcome.py
│   │   │   ├── error.py
│   │   │   ├── update_gate.py
│   │   │   └── drift.py
│   │   │
│   │   ├── knowledge/
│   │   │   ├── llm.py
│   │   │   ├── event_extractor.py
│   │   │   └── knowledge_state.py
│   │   │
│   │   ├── backtesting/
│   │   │   ├── runner.py
│   │   │   ├── metrics.py
│   │   │   └── evaluator.py
│   │   │
│   │   ├── api/
│   │   │   ├── routes.py
│   │   │   ├── websocket.py
│   │   │   └── health.py
│   │   │
│   │   └── utils/
│   │       ├── logger.py
│   │       ├── timers.py
│   │       └── serialization.py
│   │
│   ├── tests/
│   │   ├── test_features.py
│   │   ├── test_inference.py
│   │   ├── test_risk.py
│   │   ├── test_update_gate.py
│   │   └── test_pipeline.py
│   │
│   ├── requirements.txt
│   └── Dockerfile
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── hooks/
│   │   └── services/
│   ├── package.json
│   └── vite.config.js
│
├── models/
│   ├── production/
│   ├── candidates/
│   └── metadata/
│
├── data/
│   ├── raw/
│   ├── processed/
│   └── historical/
│
├── configs/
│   └── config.yaml
│
├── scripts/
│   ├── train.py
│   ├── backtest.py
│   ├── simulate.py
│   └── benchmark.py
│
├── tests/
│
├── docker-compose.yml
├── README.md
└── .env.example
```

---

# 6. Step 1 — Define the event schema

Everything should enter the system as an event.

Example:

```python
{
    "event_id": "evt_123",
    "timestamp": 1727845200.123,
    "asset": "AAPL",
    "event_type": "market",
    "price": 245.21,
    "volume": 18230,
    "source": "market_feed"
}
```

News event:

```python
{
    "event_id": "evt_124",
    "timestamp": 1727845201.213,
    "asset": "AAPL",
    "event_type": "news",
    "sentiment": 0.82,
    "importance": 0.91,
    "source": "news_feed"
}
```

Keep schemas compact.

Avoid passing large raw documents through the hot path.

---

# 7. Step 2 — Build the streaming layer

Pathway should maintain the state.

For every asset maintain features such as:

```text
price_5s
price_30s
price_5m

volume_30s
volume_5m

return_5s
return_1m
return_5m

volatility_1m
volatility_5m

momentum_1m
momentum_5m

news_sentiment_5m
news_count_5m

anomaly_score
```

Use windows instead of repeatedly querying historical data.

---

# 8. Step 3 — Use incremental computation

Never do:

```python
all_data = load_everything()
calculate_features(all_data)
```

for every incoming event.

Instead:

```text
Previous state
     +
New event
     ↓
Updated state
```

Example:

```text
volume_5m(previous)
        +
new_volume
        -
expired_volume
        ↓
volume_5m(updated)
```

This is one of the biggest performance advantages of a streaming architecture.

---

# 9. Step 4 — Train the initial ML model

Start with historical data.

Example target:

```text
Will the asset price increase during the next N seconds/minutes?
```

Possible target:

```python
target = 1 if future_return > threshold else 0
```

Train:

```text
Historical features
       ↓
XGBoost
       ↓
Validation
       ↓
Model artifact
       ↓
Production model
```

Store:

```text
model.pkl
model_version.json
feature_schema.json
training_metadata.json
```

---

# 10. Step 5 — Load the model once

Never load the model for every prediction.

Bad:

```python
def predict(x):
    model = load_model()
    return model.predict(x)
```

Good:

```python
model = load_model()

def predict(x):
    return model.predict(x)
```

The model should remain resident in memory.

---

# 11. Step 6 — Build the hot-path inference engine

The hot path should perform:

```text
Feature state
     ↓
Feature vector
     ↓
Model.predict()
     ↓
prediction
confidence
```

No:

- LLM
- database query
- disk read
- model loading
- full retraining
- external API call

---

# 12. Step 7 — Prediction ledger

Every prediction must be recorded.

Minimum record:

```python
{
    "prediction_id": "pred_001",
    "timestamp": 1727845202.11,
    "asset": "AAPL",

    "prediction": 0.84,
    "confidence": 0.87,

    "model_version": "v12",

    "feature_state_id": "state_998",

    "action": "BUY"
}
```

This is essential because the actual outcome will arrive later.

---

# 13. Step 8 — Delayed ground truth

Suppose:

```text
t0

Input A
 ↓
Model
 ↓
C = 0.84
```

Later:

```text
t1

Actual outcome B = 0.32
```

Now calculate:

```text
error = |B - C|
```

For example:

```text
|0.32 - 0.84|
= 0.52
```

---

# 14. Step 9 — Update gate

Implement:

```python
if error > UPDATE_THRESHOLD:
    incremental_update()
else:
    skip_update()
```

But the important rule is:

```text
C = prediction
B = ground truth
```

Never:

```python
train(C)
```

when C is merely the prediction.

Use:

```python
train(features, B)
```

when an update is justified.

---

# 15. Step 10 — Asynchronous model updates

The update must **never block inference**.

Bad:

```text
Prediction
 ↓
Ground truth
 ↓
Train
 ↓
WAIT
 ↓
Next prediction
```

Good:

```text
Prediction
 ↓
Next prediction
 ↓
Next prediction
 ↓
Next prediction
```

while separately:

```text
Ground truth
 ↓
Error
 ↓
Update Gate
 ↓
Incremental training
 ↓
Candidate Model
 ↓
Validation
 ↓
Production Model
```

---

# 16. Model versioning

Never overwrite the production model blindly.

Use:

```text
v1
v2
v3
...
v17
```

Update process:

```text
Production v17
       ↓
new ground truth
       ↓
incremental update
       ↓
Candidate v18
       ↓
validation
       ↓
better?
   ┌───┴───┐
  YES      NO
   │        │
   ▼        ▼
Promote   Discard
v18       v18
```

This prevents a bad online update from immediately corrupting the production model.

---

# 17. Model update strategy

Initially implement:

```text
Error threshold
+
Periodic forced update
```

Later add:

```text
Drift detection
```

So:

```python
should_update = (
    error > error_threshold
    or drift_detected
    or periodic_update_due
)
```

Do not implement complicated adaptive learning logic before the basic system works.

---

# 18. Risk engine

The model should output a prediction, not blindly execute a trade.

Example:

```text
Model:

AAPL
P(up) = 0.87
```

Then:

```text
Risk engine:

confidence >= threshold       ✓
position limit                ✓
exposure limit                ✓
volatility                    ✓
drawdown                      ✓
compliance                    ✓
```

Only then:

```text
BUY proposal
```

---

# 19. Hypothesis generation

A hypothesis should combine:

```text
ML signal
+
streaming features
+
event information
+
risk state
```

Example:

```text
AAPL

ML:
P(up) = 0.87

Momentum:
strong positive

Volume:
+34%

News sentiment:
+0.81

Volatility:
moderate

Hypothesis:
Positive short-term momentum supported by
increased volume and positive news sentiment.
```

The LLM can generate the explanation asynchronously.

The numerical ML model should remain responsible for the fast prediction.

---

# 20. LLM architecture

The LLM should consume **structured events whenever possible**.

Instead of:

```text
Every market event
 ↓
LLM
```

do:

```text
News article
 ↓
LLM
 ↓
Structured event
```

Example:

```json
{
    "asset": "AAPL",
    "event_type": "earnings",
    "sentiment": 0.81,
    "importance": 0.94,
    "revenue_surprise": 0.07,
    "guidance": "positive"
}
```

Then Pathway can consume that compact representation.

---

# 21. Backtesting

Use the same feature pipeline.

```text
Historical events
      ↓
Pathway
      ↓
Features
      ↓
ML
      ↓
Risk
      ↓
Strategy
      ↓
Backtest metrics
```

Calculate:

```text
Total return
Annualized return
Volatility
Maximum drawdown
Sharpe ratio
Win rate
Precision
Recall
False positives
Latency
```

Do not build an entirely separate feature-generation implementation for backtesting.

---

# 22. Performance engineering

## Rule 1 — Keep the hot path CPU-light

Use:

```text
Pathway
+
vectorized operations
+
small ML model
```

---

## Rule 2 — Keep models in RAM

Load once.

---

## Rule 3 — Avoid serialization

Do not constantly:

```text
Python object
 ↓
JSON
 ↓
network
 ↓
Python object
```

inside the hot path.

Use compact in-memory representations wherever possible.

---

## Rule 4 — Avoid disk I/O

Never write every event to disk synchronously.

Use buffered/asynchronous persistence.

---

## Rule 5 — Batch when appropriate

For ML inference, small micro-batches can sometimes improve throughput.

But don't introduce batching that violates your latency target.

For example:

```text
max_batch_size = 16
max_wait = 5ms
```

Only if benchmarking proves it beneficial.

---

## Rule 6 — Don't query the database for every event

Bad:

```text
event
 ↓
database query
 ↓
features
```

Good:

```text
event
 ↓
in-memory streaming state
 ↓
features
```

Persist state asynchronously.

---

## Rule 7 — Don't call external APIs in the hot path

External APIs belong in ingestion or asynchronous enrichment.

---

## Rule 8 — Don't use LLMs synchronously

This is critical.

---

# 23. Latency budget

Set an explicit latency budget.

Target example:

```text
Pathway event processing       < 20 ms
Feature generation             < 10 ms
ML inference                   < 20 ms
Risk engine                    < 5 ms
Hypothesis/rule ranking        < 10 ms
---------------------------------------
Target hot-path latency        < 100 ms
```

This leaves substantial room below a one-second requirement.

These are **engineering targets**, not guaranteed timings. Measure them on the actual deployment environment.

---

# 24. Instrument every stage

Every event should carry:

```text
event_id
timestamp
```

Record:

```text
ingestion_latency
feature_latency
model_latency
risk_latency
decision_latency
total_latency
```

Then expose:

```text
p50
p95
p99
```

rather than only average latency.

For a real-time system, **p99 latency is especially important**.

---

# 25. Benchmark endpoint

Create:

```text
POST /benchmark
```

and a script:

```bash
python scripts/benchmark.py
```

It should report:

```text
Events processed: 10000

Throughput:
XXXXX events/sec

Latency:
p50 = XX ms
p95 = XX ms
p99 = XX ms

ML inference:
p50 = XX ms
p95 = XX ms

End-to-end:
p50 = XX ms
p95 = XX ms
p99 = XX ms
```

---

# 26. Observability dashboard

The frontend should show:

### Live

```text
Events/sec
Current latency
p95 latency
p99 latency
Active assets
```

### ML

```text
Prediction
Confidence
Model version
Prediction accuracy
Update count
Last update
```

### Streaming

```text
Window state
Feature updates
News events
Anomalies
```

### Learning

```text
Predictions awaiting labels
Correct predictions
Incorrect predictions
Updates triggered
Updates skipped
Drift status
```

### Risk

```text
Exposure
Position limits
Drawdown
Rejected signals
Active alerts
```

---

# 27. API endpoints

Recommended:

```text
GET  /health
GET  /metrics
GET  /latency
GET  /model
GET  /signals
GET  /predictions
GET  /alerts
GET  /risk
GET  /learning
GET  /backtest

POST /simulate
POST /backtest
POST /model/update
```

Use WebSocket/SSE for live dashboard updates:

```text
/ws/live
```

---

# 28. Simulation mode

Because real financial APIs may not always be available, build a simulator.

```text
Historical / synthetic events
          ↓
      Event generator
          ↓
       Pathway
          ↓
       Same system
```

The simulator should reproduce:

```text
market events
news events
delayed outcomes
```

This allows the entire architecture to be demonstrated offline.

---

# 29. Failure handling

The system must continue operating if the LLM fails.

For example:

```text
LLM unavailable
      ↓
Hot path continues
      ↓
ML + risk engine continue
```

Similarly:

```text
Learning worker fails
      ↓
Inference continues with last
known-good model
```

Never allow an asynchronous component to bring down the critical path.

---

# 30. Model fallback

Always maintain:

```text
Production Model
       +
Last Known Good Model
```

If an update produces a bad candidate:

```text
Candidate v19
     ↓
Validation fails
     ↓
Discard
     ↓
Continue using v18
```

---

# 31. Security

Never hardcode API keys.

Use:

```text
.env
```

and:

```text
.env.example
```

Example:

```env
LLM_API_KEY=
MARKET_API_KEY=
NEWS_API_KEY=
```

Never commit `.env`.

---

# 32. Development phases

## Phase 1 — Minimal streaming system

Implement:

```text
Simulator
 ↓
Pathway
 ↓
Features
 ↓
XGBoost
 ↓
Signal
```

Do not add LLMs yet.

### Goal

Get the complete hot path working.

---

# Phase 2 — Risk engine

Add:

```text
Prediction
 ↓
Risk checks
 ↓
Trade proposal
```

---

# Phase 3 — Prediction ledger

Store:

```text
Prediction
Feature state
Timestamp
Model version
```

---

# Phase 4 — Delayed ground truth

Implement:

```text
Prediction C
 ↓
Delayed B
 ↓
Error
```

---

# Phase 5 — Selective online learning

Implement:

```text
Error
 ↓
Update Gate
 ↓
Skip OR Update
```

---

# Phase 6 — Async knowledge path

Add:

```text
News
 ↓
LLM/NLP
 ↓
Event extraction
 ↓
Pathway
```

---

# Phase 7 — Backtesting

Connect:

```text
Historical data
 ↓
Same pipeline
 ↓
Metrics
```

---

# Phase 8 — Frontend

Build:

```text
Live dashboard
Latency dashboard
Signals
Risk
Learning
Backtesting
```

---

# Phase 9 — Optimization

Profile everything.

Optimize only measured bottlenecks.

---

# 33. Testing strategy

## Unit tests

Test:

```text
feature calculations
risk rules
prediction error
update gate
model loading
```

---

## Streaming tests

Test:

```text
out-of-order events
missing events
duplicate events
late ground truth
multiple assets
```

---

## ML tests

Test:

```text
prediction shape
feature schema
model version
fallback model
candidate model validation
```

---

## Performance tests

Test:

```text
1k events/sec
10k events/sec
100k events/sec
```

depending on your target environment.

Measure:

```text
throughput
p50
p95
p99
CPU
RAM
```

---

# 34. Important correctness rule

The system must never introduce future information into the current prediction.

At time `t`:

```text
Allowed:

A
historical features
current streaming state
information timestamped <= t
```

Not allowed:

```text
B
future price
future news
future volume
future labels
```

This is critical for both live operation and backtesting.

---

# 35. Example end-to-end execution

At `t0`:

```text
AAPL price = 245
volume = 20k
sentiment = 0.7
```

Pathway updates:

```text
momentum = 0.81
volatility = 0.31
volume_velocity = 1.42
sentiment = 0.70
```

ML:

```text
P(up) = 0.86
```

Risk engine:

```text
confidence ✓
exposure ✓
volatility ✓
limits ✓
```

System generates:

```text
BUY proposal
```

and stores:

```text
prediction C = 0.86
```

Later the actual outcome arrives:

```text
B = 0.84
```

Error:

```text
0.02
```

Suppose:

```text
threshold = 0.10
```

Therefore:

```text
0.02 < 0.10

→ Skip update
```

No unnecessary model-training computation.

---

Later:

```text
C = 0.87
B = 0.29
```

Then:

```text
error = 0.58

0.58 > 0.10
```

Therefore:

```text
→ Trigger incremental update
→ Train using TRUE B
→ Validate candidate
→ Promote if valid
```

Meanwhile, the hot path **does not stop**.

---

# 36. Final architecture philosophy

The system should follow these rules:

```text
1. Stream instead of repeatedly querying history.

2. Maintain state instead of recomputing everything.

3. Keep ML inference lightweight.

4. Never put an LLM in the sub-second critical path.

5. Never wait for delayed labels before making the next prediction.

6. Treat predictions and labels separately.

7. Update the model only when justified.

8. Perform model updates asynchronously.

9. Never replace a production model without validation.

10. Reuse the same pipeline for backtesting.

11. Measure p50/p95/p99 latency.

12. Optimize based on profiling, not assumptions.

13. Keep asynchronous failures away from the hot path.

14. Never use future information during prediction.
```

---

# 37. Final implementation target

The final system should look like:

```text
                    ┌────────────────────┐
                    │   LIVE EVENTS      │
                    └─────────┬──────────┘
                              ↓
                    ┌────────────────────┐
                    │     PATHWAY        │
                    │ Streaming + State  │
                    └─────────┬──────────┘
                              ↓
                    ┌────────────────────┐
                    │ FEATURES           │
                    └─────────┬──────────┘
                              ↓
                 ╔══════════════════════════╗
                 ║      HOT PATH            ║
                 ║                          ║
                 ║ Fast ML                  ║
                 ║      ↓                   ║
                 ║ Risk                     ║
                 ║      ↓                   ║
                 ║ Hypothesis               ║
                 ║      ↓                   ║
                 ║ Alert / Proposal         ║
                 ╚══════════════════════════╝
                              │
                              │
             ┌────────────────┴────────────────┐
             │                                 │
             ▼                                 ▼
      ASYNC KNOWLEDGE                    LEARNING LOOP
             │                                 │
      LLM / NLP                         Ground Truth
             │                                 │
      Event extraction                  Error / Drift
             │                                 │
      Knowledge state                   Update Gate
             │                          /           \
             └──► Pathway              Skip        Update
                                        │            │
                                        └─────┬──────┘
                                              ↓
                                        Updated Model
```

## Success criteria

The project is considered complete when it can demonstrate:

- [ ] Live streaming ingestion
- [ ] Stateful Pathway processing
- [ ] Windowed features
- [ ] Aggregations
- [ ] Joins
- [ ] Fast ML inference
- [ ] Risk/constraint checks
- [ ] Hypothesis generation/ranking
- [ ] Real-time alerts/proposals
- [ ] Prediction ledger
- [ ] Delayed ground-truth matching
- [ ] Error-based update gate
- [ ] Selective incremental learning
- [ ] Asynchronous model updates
- [ ] Model versioning
- [ ] Candidate-model validation
- [ ] LLM/NLP asynchronous knowledge extraction
- [ ] Historical backtesting through the same pipeline
- [ ] Latency measurement
- [ ] p50/p95/p99 monitoring
- [ ] Failure isolation
- [ ] Model fallback
- [ ] Live dashboard
- [ ] Simulator for reproducible demonstrations

## Final principle

> **The system should spend computation only where computation adds value.**

The hot path should be extremely small:

```text
EVENT
 ↓
STATE UPDATE
 ↓
FEATURES
 ↓
FAST ML
 ↓
RISK
 ↓
DECISION
```

Everything expensive should happen **around** that path rather than **inside** it.

**Predict continuously. Learn selectively. Interpret asynchronously.**

## Run locally (Windows PowerShell)

Open PowerShell in `P1`, then run:

```powershell
Copy-Item .env.example .env
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r backend\requirements.txt
python -m uvicorn app.main:app --app-dir backend --reload
```

In a second PowerShell window, start the dashboard:

```powershell
Set-Location frontend
npm install
npm run dev
```

Open `http://localhost:5173`. The API docs are at `http://127.0.0.1:8000/docs`.
The first backend start trains and saves the initial model if no production model exists.

## Exercise and evaluate the system

With the backend running, use another terminal in `P1`:

```powershell
python scripts\simulate.py --events 1000
python scripts\backtest.py --events 1000
python scripts\benchmark.py --events 10000
```

The backtest output's `classification.accuracy` is the fraction of held-out chronological
events where the predicted up/down class matched the simulator's later five-event return.
Also inspect `precision`, `recall`, `f1`, `roc_auc`, and the confusion matrix; accuracy alone
can hide a model that favors one class. This is a synthetic-data check, not evidence of
real-market predictive accuracy. During the live simulation, `GET http://127.0.0.1:8000/metrics`
also reports `accuracy`; wait until `ground_truth` is greater than zero because accuracy is
only computed after delayed labels arrive. The benchmark reports measured throughput and
p50/p95/p99 latency for this machine. Unit tests can be run from `P1` with:

```powershell
python -m pytest backend\tests -q
```

The Pathway dependency is optional at runtime: if its dataflow cannot start, the bounded
in-memory inference path remains available and `/metrics` reports the Pathway error.
