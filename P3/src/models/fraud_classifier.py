"""Fraud probability classifier."""


def predict_fraud(features):
    from pathlib import Path
    import lightgbm as lgb
    import numpy as np

    path = Path("models/lightgbm_fraud.txt")
    if not path.exists():
        raise FileNotFoundError(f"Trained fraud model not found: {path}")
    model = lgb.Booster(model_file=str(path))
    names = ["amount", "transaction_count", "total_amount", "max_amount",
             "unique_receivers", "unique_devices", "unique_ips", "fanout",
             "fanin", "cross_border", "screening_hit"]
    row = [float((features or {}).get(name, 0) or 0) for name in names]
    return float(model.predict(np.asarray([row], dtype=float))[0])
