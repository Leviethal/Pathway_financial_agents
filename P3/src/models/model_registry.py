"""Small filesystem model registry with an explicit active-version pointer."""

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

REGISTRY = Path("models/registry")


def load_model(version=None):
    pointer = REGISTRY / "active.json"
    if version is None:
        if not pointer.exists():
            raise FileNotFoundError("No active model version is registered")
        version = json.loads(pointer.read_text(encoding="utf-8"))["version"]
    model_dir = REGISTRY / str(version)
    if not model_dir.is_dir():
        raise FileNotFoundError(f"Model version not found: {version}")
    return {"version": str(version), "path": model_dir,
            "model": model_dir / "lightgbm_fraud.txt",
            "calibrator": model_dir / "calibrator.joblib"}


def save_model(model_path="models/lightgbm_fraud.txt",
               calibrator_path="models/calibrator.joblib", version=None):
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    version = str(version or stamp)
    target = REGISTRY / version
    target.mkdir(parents=True, exist_ok=False)
    shutil.copy2(model_path, target / "lightgbm_fraud.txt")
    shutil.copy2(calibrator_path, target / "calibrator.joblib")
    return version
