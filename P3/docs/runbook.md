# Runbook

# P3 Runbook

Run commands from the `P3` directory. The supported Pathway runtime is Linux;
on Windows use WSL 2 or Docker Desktop with its Linux engine.

## Start a local demo

Install dependencies, regenerate the reference data if needed, create an input
stream, and train the included synthetic baseline:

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

The pipeline writes streaming decisions and feature snapshots to `output/`.
Stop it with Ctrl+C. To append another uniquely named transaction batch while
the pipeline runs, run `python -m scripts.generate_data --rows 100` again.

## Docker Desktop

From `P3`, first generate a transaction CSV and create the environment file:

```powershell
Copy-Item .env.example .env
python -m scripts.generate_data --rows 1000
docker compose up --build
```

Stop the service with Ctrl+C, or run `docker compose down` from another shell.
The compose service persists `data/`, `models/`, and `output/` on the host.

## Checks and model updates

```bash
python -m compileall -q src scripts
python -m pytest -q
python -m scripts.train_models
```

The checked-in model is the demo baseline. `scripts.train_models` creates a
synthetic baseline; use `src.feedback.retraining.retrain` only after placing
chronologically ordered, labeled feature rows in
`data/processed/labeled_transactions.csv`. Review and validate the challenger
before promoting it. This demo does not connect to payment APIs or a live LLM.

For a quick decision-only check, run:

```bash
python -c "from src.decision.decision_engine import make_decision; print(make_decision(False, 0.72, 'HIGH_VELOCITY'))"
```
