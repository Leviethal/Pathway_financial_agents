# Pathway Financial Agents

P1 is the real-time financial decision demo. It preserves the existing FastAPI, bounded feature state, delayed-outcome learning, risk checks, backtest, WebSocket, and React dashboard. P2 and P3 remain separate project phases.

## Current P1 flow

```mermaid
flowchart LR
  A[Seeded demo or API events] --> B[Pathway market/news Python connectors]
  B --> C[Pathway input observers]
  C --> D[Bounded event-time feature state]
  D --> E[Loaded XGBoost baseline]
  E --> F[Short/long horizon scores + temporal EWMA]
  F --> G[Weighted signal fusion]
  G --> H[Confidence, volatility regime, risk limits]
  H --> I[Cooldown + entry/exit hysteresis]
  I --> J[Proposal + prediction ledger]
  B --> K[Pathway temporal windows + news join]
  J --> L[Delayed outcomes + background candidate updates]
  J --> M[FastAPI + WebSocket]
  K --> M
  M --> N[React dashboard]
```

Market, news, and filing inputs are accepted as typed events and sent to Pathway Python connectors. A prediction is not calculated until Pathway's market input observer receives that market event; its callback updates bounded event-time features, then runs inference, fusion, and risk. News features update only after Pathway's news observer receives the news row. In parallel, Pathway computes incremental temporal market/news windows and exposes their actual table additions to the dashboard. The simulator sends market events, lightweight news, and simulated company events through the same connectors. News text enrichment is asynchronous. Delayed labels are recorded separately and candidate training runs in a background worker.

The current model paths are the existing XGBoost baseline and a lightweight temporal EWMA. There is not yet a separately trained Ridge model or TCN. The current filing endpoint sends text to asynchronous knowledge extraction; structured earnings/filing event severity is not yet part of the market feature vector. Outcome metrics are based on the simulator's delayed labels or submitted ground truth, not hardcoded chart values.

## Run on Windows with WSL Pathway

Pathway does not support the native Windows runtime. Native Windows pip installs the placeholder `pathway==0.post1`, which lacks `Schema`. There is no fallback: input and predictions fail if the real Pathway graph is unavailable. Use the included Kali WSL distro or change the distro name in the launch scripts. From repository root, install once:

```powershell
.\P1\scripts\setup_pathway_wsl.ps1
```

Start the backend in one PowerShell terminal:

```powershell
.\P1\scripts\run_backend_wsl.ps1
```

Start the dashboard in another PowerShell terminal (the script resolves the WSL IP and configures the browser API URL):

```powershell
.\P1\scripts\run_dashboard.ps1
```

Open [http://localhost:5173](http://localhost:5173), then select **Run simulator**. To verify the exact runtime independently, run `wsl -d kali-linux -- bash -lc "cd /mnt/c/Users/DAKSH/Desktop/Daksh/Coding/Hackathons/Pathway_financial_agents/P1/backend && ~/.venvs/pathway-financial/bin/python scripts/verify_pathway_runtime.py"`. Health also reports the active Python executable, Pathway import path/version, schema availability, and graph status.

## API

The API is served at the backend root: `GET /health`, `/market`, `/signals`, `/trade-proposals`, `/news`, `/performance`, `/config`, `/features`, `/metrics`, and `/backtest`. Event ingestion uses `POST /market`, `/news`, `/filings`, `/ground-truth`; demo and backtest jobs use `POST /simulate` and `POST /backtest`. Live events are sent over `/ws/live`.

## Verification and limitations

The verified WSL runtime is Python 3.14 with Pathway 0.33.0. In this workspace its interpreter was `/home/levi/.venvs/pathway-financial/bin/python` and module path was `/home/levi/.venvs/pathway-financial/lib/python3.14/site-packages/pathway/__init__.py`. The WSL backend processed a seeded 120-market-event run with 120 Pathway market input additions, 7 news/company-event additions, 600 Pathway temporal/join output additions, 120 model predictions, and 14 approved proposals. Measured event-arrival through Pathway observer, feature update, inference, and risk/decision latency was p50 19.72 ms, p95 20.08 ms, p99 20.34 ms for that run. Backend tests: 9 passed under WSL with real Pathway. `npm run build` succeeds. The browser dashboard is served at `http://localhost:5173` and configured to use the WSL API.

This is a research/demo system and does not place orders or promise returns. Native Windows execution is intentionally unsupported for the Pathway backend; use the WSL launchers. The current model is XGBoost with a temporal EWMA, not a separately trained Ridge plus TCN.
