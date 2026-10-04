# Real-Time AI Investment Decision Engine

A fast, streaming AI investment decision system built around Pathway.

The system continuously processes market data, news/RSS signals, and company events, converts them into compact real-time features, combines fast ML predictions with rule-based signals, applies risk constraints, and generates ranked investment/trade proposals.

The design prioritizes **low-latency inference, incremental processing, explainability, and realistic backtesting**.

---

## 1. Architecture

```mermaid
flowchart TD

    A[Market Stream]
    B[News / RSS Stream]
    C[Company Events]

    A --> D[Pathway Ingestion]
    B --> E[Lightweight Sentiment / Event Processing]
    C --> D
    E --> D

    D --> F[Temporal Windows]

    F --> G[Feature Engineering]
    G --> H[Temporal / ASOF Join]

    H --> I[Compact Feature Vector]

    I --> J[Ridge / Logistic Model]
    I --> K[Small Temporal TCN]

    J --> L[Signal Fusion]
    K --> L

    L --> M[Multi-Horizon Prediction]
    M --> N[Regime + Risk Layer]

    N --> O[Threshold + Hysteresis]

    O --> P[Trade Proposal]
    O --> Q[No Trade]

    P --> R[Backtest / Replay]
    R --> S[Performance Metrics]

    R --> T[Outcome / Feedback]
    T --> U[Periodic Model Update]

    P --> V[Real-Time Dashboard]
    S --> V
```

---

# 2. Design Goals

The system is designed around five goals:

1. **Fast real-time processing**
2. **Multimodal signal ingestion**
3. **Small and efficient ML models**
4. **Risk-aware investment decisions**
5. **Continuous evaluation and adaptation**

The hot path intentionally avoids expensive LLM calls.

---

# 3. Input Streams

## 3.1 Market Stream

The primary numerical stream contains:

- ticker
- timestamp
- price
- volume
- returns
- momentum
- volatility
- volume/price velocity

These values form the foundation of the real-time feature vector.

---

## 3.2 News / RSS Stream

News is converted into lightweight structured signals:

- ticker/company
- timestamp
- headline
- sentiment
- event type
- event severity
- event recency

The hot path should not invoke a large LLM for every headline.

---

## 3.3 Company Event Stream

The system can consume lower-frequency events such as:

- earnings
- filings
- corporate announcements
- other important company events

These are joined with market state using their timestamps.

---

# 4. Pathway Processing

Pathway is used as the streaming computation layer.

The main processing stages are:

```text
Live Sources
    ↓
Pathway Ingestion
    ↓
Temporal Windows
    ↓
Feature Aggregation
    ↓
Temporal Join
    ↓
ML Inference
    ↓
Decision
```

The system should use incremental computation rather than repeatedly processing the complete historical dataset.

---

# 5. Temporal Windows

Temporal windows generate real-time features such as:

- rolling returns
- momentum
- volatility
- volume change
- recent news count
- sentiment aggregation
- event frequency
- event recency

Only a compact set of high-value features should be retained.

The goal is not maximum feature count.

The goal is **maximum useful information per unit of latency**.

---

# 6. Temporal Join

Market state is joined with the latest relevant:

- sentiment
- news
- event
- event severity

using ticker/company identity and timestamp.

Future information must never enter an earlier prediction.

For example:

```text
10:00 Market Update
10:01 News Arrives
10:01 News becomes eligible
10:02 Decision can use the news
```

The 10:01 news must not influence the 10:00 decision.

---

# 7. Feature Vector

The final feature vector is intentionally compact.

### Market

```text
return_short
return_medium
momentum
volatility
volume_change
```

### News

```text
sentiment
sentiment_change
recent_news_count
event_type
event_severity
event_recency
```

### Company events

```text
earnings_indicator
filing_indicator
corporate_event_indicator
event_severity
event_recency
```

---

# 8. ML Layer

Two primary model paths are used.

## 8.1 Ridge / Logistic Model

The linear model provides:

- very fast inference
- interpretability
- baseline performance
- fallback behavior

It is also useful for determining whether the more complex temporal model is actually adding value.

---

## 8.2 Small Temporal Model

A lightweight TCN processes recent feature snapshots.

Conceptually:

```text
t-3
 ↓
t-2
 ↓
t-1
 ↓
t
 ↓
TCN
 ↓
Directional probabilities
```

The model predicts:

```text
LONG
NEUTRAL
SHORT
```

The temporal model is intentionally small to preserve inference speed.

---

# 9. Multi-Horizon Prediction

The system evaluates at least two prediction horizons.

```text
                 ┌── Short Horizon
Feature Sequence ┤
                 └── Long Horizon
```

Example:

```text
Short horizon → LONG 0.72
Long horizon  → LONG 0.68
```

Strong agreement increases confidence.

Example of disagreement:

```text
Short horizon → LONG
Long horizon  → SHORT
```

This should normally result in:

```text
WAIT / LOW CONFIDENCE
```

rather than an aggressive trade.

---

# 10. Signal Fusion

The final signal combines:

- Ridge prediction
- TCN prediction
- short-horizon prediction
- long-horizon prediction
- momentum
- sentiment
- event signals
- model disagreement

Conceptually:

```text
Ridge
  +
TCN
  +
Momentum
  +
Sentiment
  +
Events
  -
Uncertainty
       ↓
Final Investment Score
```

Weights must remain configurable.

---

# 11. Regime and Risk Layer

The system classifies the current environment.

Example regimes:

```text
LOW_VOLATILITY
NORMAL
HIGH_VOLATILITY
EXTREME_VOLATILITY
```

Example behavior:

```text
NORMAL
→ normal trading

HIGH_VOLATILITY
→ reduce confidence/exposure

EXTREME_VOLATILITY
→ block new proposals
```

Additional configurable constraints can include:

- maximum position
- maximum trades
- cooldown
- holding period
- minimum confidence

---

# 12. Threshold and Hysteresis

A signal should not change from BUY → SELL because of tiny score fluctuations.

Example:

```text
BUY threshold  = +0.65
SELL threshold = -0.65
```

An exit threshold can be separated from the entry threshold.

Example:

```text
Entry: +0.65
Exit:  +0.30
```

This creates hysteresis and reduces unnecessary switching.

---

# 13. Trade Proposal

Every accepted signal produces a structured proposal.

Example:

```json
{
  "ticker": "ABC",
  "direction": "LONG",
  "score": 0.78,
  "confidence": 0.84,
  "regime": "NORMAL",
  "expected_return": 0.012,
  "risk_score": 0.23,
  "reasons": [
    "positive momentum",
    "positive news sentiment",
    "multi-horizon agreement"
  ]
}
```

This system is for decision support and simulation.

It does not execute real trades.

---

# 14. Backtesting

Every strategy should be evaluated using historical/replay data.

Metrics include:

- gross return
- net return
- transaction costs
- number of trades
- win rate
- Sharpe ratio
- maximum drawdown
- signal accuracy

Transaction costs must be included.

A high prediction accuracy alone does not establish a useful trading strategy.

---

# 15. Feedback Loop

After an outcome becomes available:

```text
Prediction
    ↓
Actual Outcome
    ↓
Prediction Error
    ↓
PnL
    ↓
Performance Store
    ↓
Periodic Model Update
```

The model should not be retrained on every event.

Inference remains continuous while model updates happen periodically or after a configurable amount of new labelled data.

---

# 16. Performance Strategy

The hot path is:

```text
Market / News / Events
        ↓
Pathway
        ↓
Windows
        ↓
Temporal Join
        ↓
Compact Features
        ↓
Ridge + TCN
        ↓
Signal Fusion
        ↓
Risk
        ↓
Decision
```

Avoid:

- LLM calls per event
- model loading per event
- full dataset recomputation
- unnecessary network requests
- training during inference
- unnecessarily large neural networks

Models should be loaded once and reused.

---

# 17. Dashboard

The web interface should display live pipeline output.

## Market

- selected ticker
- current price
- return
- momentum
- volatility

## Signal

- LONG / NEUTRAL / SHORT
- final score
- confidence
- regime

## Model Breakdown

```text
Ridge
TCN
Short Horizon
Long Horizon
Model Agreement
```

## News

- latest headline
- sentiment
- event type
- timestamp

## Trade Proposal

- asset
- direction
- score
- confidence
- expected return
- risk
- reasons

## Performance

- cumulative PnL
- Sharpe
- maximum drawdown
- win rate
- number of trades

## Charts

- price over time
- signal score
- cumulative PnL

---

# 18. Demo Mode

The application must work without external APIs.

Demo mode generates simulated:

- market updates
- news
- company events

and sends them through the **same Pathway pipeline**.

It must NOT bypass the architecture.

```text
Demo Source
    ↓
Pathway
    ↓
Features
    ↓
Models
    ↓
Decision
    ↓
Dashboard
```

The UI must clearly indicate when data is simulated.

---

# 19. Suggested Project Structure

Adapt this to the existing P1 repository rather than blindly recreating it.

```text
backend/
├── app/
│   ├── ingestion/
│   ├── features/
│   ├── models/
│   ├── signals/
│   ├── risk/
│   ├── backtest/
│   ├── state/
│   ├── api/
│   └── config/
│
├── tests/
└── ...

frontend/
├── src/
└── ...

configs/
data/
models/
scripts/
docs/
```

---

# 20. API

Recommended endpoints:

```text
GET /health
GET /market
GET /signals
GET /trade-proposals
GET /news
GET /performance
GET /config
```

If practical, use WebSocket/SSE for live updates.

Otherwise use efficient polling.

---

# 21. Configuration

Keep tunable parameters outside the source code.

Example:

```text
BUY_THRESHOLD
SELL_THRESHOLD
EXIT_THRESHOLD

SHORT_HORIZON
LONG_HORIZON

COOLDOWN
MAX_POSITION
MAX_TRADES

VOLATILITY_LIMIT

TRANSACTION_COST

MODEL_WEIGHTS

UPDATE_INTERVAL
```

---

# 22. Running the Project

The exact commands depend on the existing P1 implementation.

After implementation, the project should provide simple commands similar to:

```bash
# Start backend
python -m ...

# Start Pathway pipeline
python -m ...

# Start frontend
npm install
npm run dev
```

The final README must contain the exact commands verified by the implementation.

---

# 23. Testing

The following should be verified:

- backend starts
- Pathway pipeline starts
- demo stream works
- market events are processed
- news events are processed
- company events are processed
- temporal windows update
- joins work
- Ridge inference works
- TCN inference works
- signal fusion works
- risk regime works
- thresholds work
- hysteresis works
- trade proposal is generated
- backtest works
- dashboard updates
- malformed input is handled
- missing news/events are handled
- high volatility is handled
- model disagreement is handled

---

# 24. Important Integrity Rules

Never hardcode:

- model predictions
- confidence
- PnL
- trade proposals
- performance metrics
- chart values

All dashboard values must originate from the actual running system.

If demo data is simulated, explicitly label it as simulated.

Never use future information when generating a historical prediction.

---

# 25. Limitations

This system is a research/demo investment decision engine.

It does not guarantee profitability.

Model confidence is not a guarantee of correctness.

Backtest performance depends on:

- data quality
- execution assumptions
- transaction costs
- latency
- feature availability
- market regime

The research source also demonstrates why a positive historical result should not automatically be treated as a reliable trading edge: the documented temporal prototype performed positively on one dataset but negatively on the other, and the research did not establish reliable profitability across both.

---

# 26. Future Improvements

Potential future extensions:

1. More sophisticated online learning
2. Better regime detection
3. Improved event classification
4. Additional alternative data
5. More advanced uncertainty estimation
6. Portfolio-level optimization
7. PnL-aware model training
8. More robust walk-forward evaluation
9. Production-grade external data connectors
10. LLM-based asynchronous investment research

These should only be added after the fast core pipeline is stable.

---

## Final Architecture Philosophy

The project deliberately separates:

```text
FAST HOT PATH
Market + News + Events
        ↓
Pathway
        ↓
Features
        ↓
Small ML
        ↓
Decision
```

from:

```text
SLOW BACKGROUND PATH
LLM analysis
Research
Retraining
Calibration
Historical analysis
```

This separation allows the system to remain responsive while still providing richer AI-assisted investment intelligence.