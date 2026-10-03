"""Periodic LightGBM retraining and validation."""


def retrain():
    """Train and calibrate from chronological labeled rows; save as challenger.

    ``rows`` must be ordered by event time and contain the train module feature
    columns plus ``is_fraud``. The newest 20% is held out for calibration.
    """
    import json
    from pathlib import Path

    import joblib
    import lightgbm as lgb
    import numpy as np
    from sklearn.isotonic import IsotonicRegression

    from src.models.train import FEATURES
    from src.models.model_registry import save_model

    rows = Path("data/processed/labeled_transactions.csv")
    if not rows.exists():
        raise FileNotFoundError(f"Labeled training data not found: {rows}")
    import pandas as pd
    frame = pd.read_csv(rows).sort_values("event_time")
    if len(frame) < 20 or "is_fraud" not in frame:
        raise ValueError("At least 20 chronologically labeled rows are required")
    split = max(1, int(len(frame) * 0.8))
    train, calibration = frame.iloc[:split], frame.iloc[split:]
    model = lgb.LGBMClassifier(n_estimators=150, learning_rate=0.05,
                               num_leaves=31, random_state=42)
    model.fit(train[FEATURES], train["is_fraud"].astype(int))
    raw = model.predict_proba(calibration[FEATURES])[:, 1]
    calibrator = IsotonicRegression(out_of_bounds="clip").fit(
        raw, calibration["is_fraud"].astype(int)
    )
    model_path = Path("models/challenger_lightgbm.txt")
    calibrator_path = Path("models/challenger_calibrator.joblib")
    model.booster_.save_model(str(model_path))
    joblib.dump(calibrator, calibrator_path)
    version = save_model(model_path, calibrator_path)
    metadata = {"version": version, "validated": False,
                "rows": len(frame), "train_rows": len(train),
                "calibration_rows": len(calibration)}
    (Path("models/registry") / "challenger.json").write_text(
        json.dumps(metadata, indent=2), encoding="utf-8"
    )
    return metadata
