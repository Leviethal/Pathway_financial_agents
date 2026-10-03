from pathlib import Path

ROOT = Path("financial_intelligence")

files = {
    "backend/app/__init__.py": "",
    "backend/app/main.py": "",
    
    "backend/app/config/__init__.py": "",
    "backend/app/config/settings.py": "",
    "backend/app/config/thresholds.py": "",

    "backend/app/ingestion/__init__.py": "",
    "backend/app/ingestion/market.py": "",
    "backend/app/ingestion/news.py": "",
    "backend/app/ingestion/filings.py": "",
    "backend/app/ingestion/simulator.py": "",

    "backend/app/streaming/__init__.py": "",
    "backend/app/streaming/pipeline.py": "",
    "backend/app/streaming/windows.py": "",
    "backend/app/streaming/aggregations.py": "",
    "backend/app/streaming/joins.py": "",

    "backend/app/features/__init__.py": "",
    "backend/app/features/price.py": "",
    "backend/app/features/volume.py": "",
    "backend/app/features/volatility.py": "",
    "backend/app/features/momentum.py": "",
    "backend/app/features/sentiment.py": "",
    "backend/app/features/anomaly.py": "",

    "backend/app/models/__init__.py": "",
    "backend/app/models/inference.py": "",
    "backend/app/models/trainer.py": "",
    "backend/app/models/online_update.py": "",
    "backend/app/models/registry.py": "",
    "backend/app/models/model_loader.py": "",

    "backend/app/risk/__init__.py": "",
    "backend/app/risk/engine.py": "",
    "backend/app/risk/limits.py": "",
    "backend/app/risk/constraints.py": "",

    "backend/app/hypotheses/__init__.py": "",
    "backend/app/hypotheses/generator.py": "",
    "backend/app/hypotheses/ranker.py": "",

    "backend/app/learning/__init__.py": "",
    "backend/app/learning/prediction_ledger.py": "",
    "backend/app/learning/outcome.py": "",
    "backend/app/learning/error.py": "",
    "backend/app/learning/update_gate.py": "",
    "backend/app/learning/drift.py": "",

    "backend/app/knowledge/__init__.py": "",
    "backend/app/knowledge/llm.py": "",
    "backend/app/knowledge/event_extractor.py": "",
    "backend/app/knowledge/knowledge_state.py": "",

    "backend/app/backtesting/__init__.py": "",
    "backend/app/backtesting/runner.py": "",
    "backend/app/backtesting/metrics.py": "",
    "backend/app/backtesting/evaluator.py": "",

    "backend/app/api/__init__.py": "",
    "backend/app/api/routes.py": "",
    "backend/app/api/websocket.py": "",
    "backend/app/api/health.py": "",

    "backend/app/utils/__init__.py": "",
    "backend/app/utils/logger.py": "",
    "backend/app/utils/timers.py": "",
    "backend/app/utils/serialization.py": "",

    "backend/tests/__init__.py": "",
    "backend/tests/test_features.py": "",
    "backend/tests/test_inference.py": "",
    "backend/tests/test_risk.py": "",
    "backend/tests/test_update_gate.py": "",
    "backend/tests/test_pipeline.py": "",

    "frontend/src/components/.gitkeep": "",
    "frontend/src/pages/.gitkeep": "",
    "frontend/src/hooks/.gitkeep": "",
    "frontend/src/services/.gitkeep": "",

    "models/production/.gitkeep": "",
    "models/candidates/.gitkeep": "",
    "models/metadata/.gitkeep": "",

    "data/raw/.gitkeep": "",
    "data/processed/.gitkeep": "",
    "data/historical/.gitkeep": "",

    "configs/config.yaml": "",

    "scripts/train.py": "",
    "scripts/backtest.py": "",
    "scripts/simulate.py": "",
    "scripts/benchmark.py": "",

    ".env.example": """# API keys
LLM_API_KEY=
MARKET_API_KEY=
NEWS_API_KEY=

# Application
ENVIRONMENT=development
LOG_LEVEL=INFO

# Model
MODEL_PATH=models/production/model.pkl
MODEL_VERSION=v1

# Streaming
WINDOW_5S=5
WINDOW_30S=30
WINDOW_5M=300

# Learning
UPDATE_THRESHOLD=0.10
DRIFT_THRESHOLD=0.20
FORCED_UPDATE_INTERVAL=3600

# Performance
MAX_BATCH_SIZE=16
MAX_BATCH_WAIT_MS=5
""",

    ".gitignore": """__pycache__/
*.py[cod]
*.so
.venv/
venv/
.env
.pytest_cache/
.mypy_cache/
.vscode/
.idea/

node_modules/
dist/
build/

data/raw/*
data/processed/*
data/historical/*

models/production/*
models/candidates/*

*.log
""",

    "backend/requirements.txt": """pathway
fastapi
uvicorn[standard]
pydantic
pydantic-settings
numpy
pandas
scikit-learn
xgboost
joblib
python-dotenv
pytest
httpx
psutil
""",

    "frontend/package.json": """{
  "name": "financial-intelligence-frontend",
  "private": true,
  "version": "1.0.0",
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "vite build",
    "preview": "vite preview"
  },
  "dependencies": {
    "react": "^19.0.0",
    "react-dom": "^19.0.0"
  },
  "devDependencies": {
    "@vitejs/plugin-react": "^4.0.0",
    "vite": "^7.0.0"
  }
}
""",

    "docker-compose.yml": """services:

  backend:
    build:
      context: ./backend
    env_file:
      - .env
    ports:
      - "8000:8000"
    volumes:
      - ./models:/app/models
      - ./data:/app/data

  frontend:
    image: node:22-alpine
    working_dir: /app
    volumes:
      - ./frontend:/app
    ports:
      - "5173:5173"
    command: sh -c "npm install && npm run dev -- --host 0.0.0.0"
    depends_on:
      - backend
""",

    "backend/Dockerfile": """FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY tests ./tests
COPY ../models ./models

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
""",

    "README.md": """# Financial Intelligence Platform

Selective Adaptive Streaming Intelligence.

Core principle:

Predict continuously.
Learn selectively.
Interpret asynchronously.

See the implementation architecture and Codex implementation instructions before modifying the system.
""",
}


def create_project():
    ROOT.mkdir(exist_ok=True)

    for relative_path, content in files.items():
        path = ROOT / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)

        if not path.exists():
            path.write_text(content, encoding="utf-8")

    print(f"Created project template at: {ROOT.resolve()}")
    print(f"Created {len(files)} files/directories.")


if __name__ == "__main__":
    create_project()