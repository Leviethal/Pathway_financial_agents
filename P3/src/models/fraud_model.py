from pathlib import Path

import joblib
import lightgbm as lgb
import numpy as np
import pathway as pw


MODEL_PATH=Path("models/lightgbm_fraud.txt")
CALIBRATOR_PATH=Path("models/calibrator.joblib")

ACTIVE_POINTER=Path("models/registry/active.json")
if ACTIVE_POINTER.exists():
    import json
    active_version=json.loads(ACTIVE_POINTER.read_text(encoding="utf-8"))["version"]
    active_dir=Path("models/registry")/str(active_version)
    MODEL_PATH=active_dir/"lightgbm_fraud.txt"
    CALIBRATOR_PATH=active_dir/"calibrator.joblib"

MODEL=lgb.Booster(model_file=str(MODEL_PATH))
CALIBRATOR=joblib.load(CALIBRATOR_PATH)


FEATURES=[
    "amount",
    "transaction_count",
    "total_amount",
    "max_amount",
    "unique_receivers",
    "unique_devices",
    "unique_ips",
    "fanout",
    "fanin",
    "cross_border",
    "screening_hit",
]


def predict(
    amount,
    transaction_count,
    total_amount,
    max_amount,
    unique_receivers,
    unique_devices,
    unique_ips,
    fanout,
    fanin,
    cross_border,
    screening_hit
):

    x=np.array([[
        float(amount or 0),
        float(transaction_count or 0),
        float(total_amount or 0),
        float(max_amount or 0),
        float(unique_receivers or 0),
        float(unique_devices or 0),
        float(unique_ips or 0),
        float(fanout or 0),
        float(fanin or 0),
        float(cross_border or 0),
        float(screening_hit or 0),
    ]])

    raw=float(
        MODEL.predict(x)[0]
    )

    calibrated=float(
        CALIBRATOR.predict([raw])[0]
    )

    return raw,calibrated


@pw.udf(return_type=float)
def predict_raw(
    amount,
    transaction_count,
    total_amount,
    max_amount,
    unique_receivers,
    unique_devices,
    unique_ips,
    fanout,
    fanin,
    cross_border,
    screening_hit
):
    raw, _ = predict(
        amount,
        transaction_count,
        total_amount,
        max_amount,
        unique_receivers,
        unique_devices,
        unique_ips,
        fanout,
        fanin,
        cross_border,
        screening_hit
    )
    return raw


@pw.udf(return_type=float)
def predict_calibrated(
    amount,
    transaction_count,
    total_amount,
    max_amount,
    unique_receivers,
    unique_devices,
    unique_ips,
    fanout,
    fanin,
    cross_border,
    screening_hit
):
    _, calibrated = predict(
        amount,
        transaction_count,
        total_amount,
        max_amount,
        unique_receivers,
        unique_devices,
        unique_ips,
        fanout,
        fanin,
        cross_border,
        screening_hit
    )
    return calibrated
