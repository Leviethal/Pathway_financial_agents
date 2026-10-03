from __future__ import annotations

import math
import pickle
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Mapping, Sequence

import numpy as np

try:
    import lightgbm as lgb
except Exception:
    lgb = None

from river import anomaly, linear_model, preprocessing


Number = float | int
FeatureMap = Mapping[str, Number]


DEFAULT_MODEL_FEATURES: List[str] = [
    # transaction
    "log_amount",
    "hour_sin",
    "hour_cos",
    "is_international",
    # behaviour
    "amount_zscore",
    "amount_vs_mean",
    "device_new",
    "country_new",
    "beneficiary_new",
    "seconds_since_last_tx_log",
    # velocity
    "tx_count_1m",
    "tx_count_5m",
    "tx_count_1h",
    "amount_sum_5m_log",
    "amount_sum_1h_log",
    # flow
    "inflow_5m_log",
    "outflow_5m_log",
    "inflow_outflow_ratio",
    # graph-like
    "receiver_unique_senders",
    "sender_unique_receivers",
    "shared_device_count",
    "rapid_cycle_flag",
    # screening
    "sender_sanctioned",
    "receiver_sanctioned",
    "sender_blacklisted",
    "receiver_blacklisted",
    # deterministic rule indicators
    "velocity_rule",
    "amount_rule",
    "geography_rule",
    "screening_rule",
    # aggregate risk signals supplied by app.py
    "graph_risk",
    "rule_risk",
]

DEFAULT_ANOMALY_FEATURES: List[str] = [
    "log_amount",
    "amount_zscore",
    "amount_vs_mean",
    "device_new",
    "country_new",
    "beneficiary_new",
    "seconds_since_last_tx_log",
    "tx_count_1m",
    "tx_count_5m",
    "amount_sum_5m_log",
    "inflow_outflow_ratio",
]


def _safe_float(v: Number | None, default: float = 0.0) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if not math.isfinite(x):
        return default
    return x


def vectorize(features: FeatureMap, names: Sequence[str]) -> np.ndarray:
    """Create a deterministic float32 vector from a feature dictionary."""
    return np.asarray(
        [_safe_float(features.get(name, 0.0)) for name in names],
        dtype=np.float32,
    )


@dataclass
class PlattCalibrator:
    """
    Small dependency-free sigmoid calibrator.

    calibrated_p = sigmoid(a * logit(raw_p) + b)

    Defaults are identity-like (a=1, b=0). fit() uses simple gradient descent.
    It can later be replaced by isotonic/sklearn without changing FraudModels.
    """

    a: float = 1.0
    b: float = 0.0
    fitted: bool = False

    @staticmethod
    def _clip_p(p: np.ndarray) -> np.ndarray:
        return np.clip(p.astype(np.float64), 1e-6, 1.0 - 1e-6)

    @staticmethod
    def _sigmoid(z: np.ndarray | float) -> np.ndarray | float:
        z = np.clip(z, -35.0, 35.0)
        return 1.0 / (1.0 + np.exp(-z))

    def transform_one(self, raw_p: float) -> float:
        p = min(max(float(raw_p), 1e-6), 1.0 - 1e-6)
        logit = math.log(p / (1.0 - p))
        z = max(min(self.a * logit + self.b, 35.0), -35.0)
        return float(1.0 / (1.0 + math.exp(-z)))

    def transform(self, raw_p: Sequence[float]) -> np.ndarray:
        p = self._clip_p(np.asarray(raw_p))
        logits = np.log(p / (1.0 - p))
        return np.asarray(self._sigmoid(self.a * logits + self.b), dtype=np.float64)

    def fit(
        self,
        raw_p: Sequence[float],
        y: Sequence[int],
        *,
        lr: float = 0.05,
        steps: int = 800,
        l2: float = 1e-3,
    ) -> "PlattCalibrator":
        p = self._clip_p(np.asarray(raw_p))
        labels = np.asarray(y, dtype=np.float64)

        if len(p) == 0 or len(np.unique(labels)) < 2:
            self.fitted = False
            return self

        x = np.log(p / (1.0 - p))
        a, b = float(self.a), float(self.b)

        for _ in range(steps):
            pred = self._sigmoid(a * x + b)
            err = pred - labels
            da = float(np.mean(err * x) + l2 * a)
            db = float(np.mean(err))
            a -= lr * da
            b -= lr * db

        self.a, self.b, self.fitted = a, b, True
        return self


@dataclass
class FraudScore:
    anomaly_score: float
    raw_fraud_probability: float
    fraud_probability: float
    online_fraud_probability: float
    lightgbm_ready: bool
    online_model_ready: bool


@dataclass
class FraudModels:
    """
    Minimal model layer for the fraud architecture.

    - River Half-Space Trees: online anomaly score
    - LightGBM: supervised fraud probability, periodically retrained
    - PlattCalibrator: calibrated probability
    - Persistence: online state pickle + LightGBM text model

    app.py will own rules, graph state, fusion and final action policy.
    """

    state_dir: str | Path = "state"
    model_feature_names: List[str] = field(
        default_factory=lambda: list(DEFAULT_MODEL_FEATURES)
    )
    anomaly_feature_names: List[str] = field(
        default_factory=lambda: list(DEFAULT_ANOMALY_FEATURES)
    )
    hst_n_trees: int = 20
    hst_height: int = 8
    hst_window_size: int = 100
    seed: int = 42

    def __post_init__(self) -> None:
        self.state_dir = Path(self.state_dir)
        self.state_dir.mkdir(parents=True, exist_ok=True)

        self.online_path = self.state_dir / "online.pkl"
        self.lgbm_path = self.state_dir / "lightgbm.txt"

        self.hst = anomaly.HalfSpaceTrees(
            n_trees=self.hst_n_trees,
            height=self.hst_height,
            window_size=self.hst_window_size,
            seed=self.seed,
        )
        self.lgbm_model = None
        self.calibrator = PlattCalibrator()

        # Supervised River challenger. This is the true delayed-label
        # learn_one(X, y) path from the architecture. It stays out of the
        # production fusion until explicitly promoted.
        self.online_classifier = (
            preprocessing.StandardScaler()
            | linear_model.LogisticRegression()
        )
        self.online_labels = 0

        self.seen_online = 0

    # ------------------------------------------------------------------
    # Anomaly model
    # ------------------------------------------------------------------
    def _anomaly_dict(self, features: FeatureMap) -> Dict[str, float]:
        """
        Half-Space Trees assume bounded features (River defaults to [0, 1]).
        The supervised model can use raw engineered values, but the anomaly
        detector receives a stable bounded representation.
        """

        def unit(x: float) -> float:
            return min(max(float(x), 0.0), 1.0)

        z = _safe_float(features.get("amount_zscore", 0.0))
        amount_ratio = max(_safe_float(features.get("amount_vs_mean", 0.0)), 0.0)
        flow_ratio = max(_safe_float(features.get("inflow_outflow_ratio", 0.0)), 0.0)

        return {
            "log_amount": unit(_safe_float(features.get("log_amount")) / 15.0),
            "amount_zscore": unit((max(min(z, 8.0), -8.0) + 8.0) / 16.0),
            "amount_vs_mean": unit(math.log1p(amount_ratio) / math.log(81.0)),
            "device_new": unit(_safe_float(features.get("device_new"))),
            "country_new": unit(_safe_float(features.get("country_new"))),
            "beneficiary_new": unit(_safe_float(features.get("beneficiary_new"))),
            "seconds_since_last_tx_log": unit(
                _safe_float(features.get("seconds_since_last_tx_log"))
                / math.log1p(86400.0)
            ),
            "tx_count_1m": unit(_safe_float(features.get("tx_count_1m")) / 10.0),
            "tx_count_5m": unit(_safe_float(features.get("tx_count_5m")) / 30.0),
            "amount_sum_5m_log": unit(
                _safe_float(features.get("amount_sum_5m_log")) / 18.0
            ),
            "inflow_outflow_ratio": unit(flow_ratio / (1.0 + flow_ratio)),
        }

    def anomaly_score(self, features: FeatureMap, *, learn: bool = True) -> float:
        """Score the current point first, then optionally learn it online."""
        x = self._anomaly_dict(features)
        score = float(self.hst.score_one(x))
        score = min(max(score, 0.0), 1.0)

        if learn:
            self.hst.learn_one(x)
            self.seen_online += 1

        return score

    # ------------------------------------------------------------------
    # LightGBM supervised model
    # ------------------------------------------------------------------
    @property
    def lightgbm_ready(self) -> bool:
        return self.lgbm_model is not None

    def _cold_start_probability(
        self,
        features: FeatureMap,
        anomaly_score: float,
    ) -> float:
        """
        Conservative deterministic fallback until the first LightGBM model exists.

        This only makes the MVP runnable from boot. Once enough labels accumulate,
        periodic LightGBM training replaces it automatically.
        """
        z = -3.2
        z += 1.35 * min(abs(_safe_float(features.get("amount_zscore"))), 8.0) / 4.0
        z += 0.80 * _safe_float(features.get("device_new"))
        z += 0.75 * _safe_float(features.get("country_new"))
        z += 0.65 * _safe_float(features.get("beneficiary_new"))
        z += 0.85 * min(_safe_float(features.get("tx_count_1m")) / 6.0, 1.5)
        z += 1.80 * _safe_float(features.get("screening_rule"))
        z += 0.75 * _safe_float(features.get("graph_risk"))
        z += 1.25 * float(anomaly_score)
        z = max(min(z, 35.0), -35.0)
        return float(1.0 / (1.0 + math.exp(-z)))

    def predict_raw_probability(
        self,
        features: FeatureMap,
        anomaly_score: float,
    ) -> float:
        if self.lgbm_model is None:
            return self._cold_start_probability(features, anomaly_score)

        x = vectorize(features, self.model_feature_names).reshape(1, -1)
        p = float(self.lgbm_model.predict_proba(x)[0, 1])
        return min(max(p, 0.0), 1.0)

    def predict(
        self,
        features: FeatureMap,
        *,
        learn_anomaly: bool = True,
    ) -> FraudScore:
        anomaly_value = self.anomaly_score(features, learn=learn_anomaly)
        raw_p = self.predict_raw_probability(features, anomaly_value)
        calibrated_p = self.calibrator.transform_one(raw_p)

        online_probs = self.online_classifier.predict_proba_one(
            {k: _safe_float(v) for k, v in features.items()}
        )
        online_p = float(
            online_probs.get(1, online_probs.get(True, 0.5))
            if online_probs
            else 0.5
        )

        return FraudScore(
            anomaly_score=anomaly_value,
            raw_fraud_probability=raw_p,
            fraud_probability=calibrated_p,
            online_fraud_probability=min(max(online_p, 0.0), 1.0),
            lightgbm_ready=self.lightgbm_ready,
            online_model_ready=self.online_labels >= 20,
        )

    def retrain_lightgbm(
        self,
        rows: Sequence[FeatureMap],
        labels: Sequence[int],
        *,
        calibrate: bool = True,
        valid_fraction: float = 0.2,
    ) -> Dict[str, float]:
        """
        Periodic champion training using a time-ordered holdout split.
        """
        if lgb is None:
            raise RuntimeError(
                "lightgbm is not installed. Install it with: pip install lightgbm"
            )
        if len(rows) != len(labels):
            raise ValueError("rows and labels must have the same length")
        if len(rows) < 30:
            raise ValueError("Need at least 30 labelled rows for MVP retraining")

        X = np.vstack([vectorize(row, self.model_feature_names) for row in rows])
        y = np.asarray(labels, dtype=np.int32)

        split = max(1, int(len(X) * (1.0 - valid_fraction)))
        split = min(split, len(X) - 1)
        X_train, y_train = X[:split], y[:split]
        X_valid, y_valid = X[split:], y[split:]

        if len(np.unique(y_train)) < 2:
            raise ValueError("Training slice needs both legitimate and fraud labels")

        model = lgb.LGBMClassifier(
            n_estimators=250,
            learning_rate=0.04,
            num_leaves=31,
            subsample=0.9,
            colsample_bytree=0.9,
            reg_lambda=1.0,
            class_weight="balanced",
            random_state=self.seed,
            n_jobs=-1,
            verbosity=-1,
        )

        callbacks = []
        if len(np.unique(y_valid)) >= 2:
            callbacks.append(lgb.early_stopping(30, verbose=False))

        model.fit(
            X_train,
            y_train,
            eval_set=[(X_valid, y_valid)],
            callbacks=callbacks,
        )

        valid_raw = model.predict_proba(X_valid)[:, 1]

        if calibrate and len(np.unique(y_valid)) >= 2:
            calibrator = PlattCalibrator().fit(valid_raw, y_valid)
        else:
            calibrator = PlattCalibrator()

        self.lgbm_model = model
        self.calibrator = calibrator
        self.save()

        valid_cal = self.calibrator.transform(valid_raw)
        eps = 1e-9
        brier = float(np.mean((valid_cal - y_valid) ** 2))
        logloss = float(
            -np.mean(
                y_valid * np.log(valid_cal + eps)
                + (1 - y_valid) * np.log(1 - valid_cal + eps)
            )
        )

        return {
            "train_rows": float(len(X_train)),
            "valid_rows": float(len(X_valid)),
            "valid_brier": brier,
            "valid_logloss": logloss,
            "best_iteration": float(getattr(model, "best_iteration_", 0) or 0),
        }

    # ------------------------------------------------------------------
    # Delayed ground truth / online update
    # ------------------------------------------------------------------
    def learn_online(self, features: FeatureMap, label: int) -> None:
        """
        Learn from delayed validated ground truth.

        Half-Space Trees already learned X when the transaction arrived, so the
        anomaly model is not updated a second time. The supervised River
        classifier, however, is updated here with learn_one(X, y), exactly when
        the fraud / legitimate label becomes available.
        """
        if label not in (0, 1):
            raise ValueError("label must be 0 or 1")

        x = {k: _safe_float(v) for k, v in features.items()}
        self.online_classifier.learn_one(x, label)
        self.online_labels += 1

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------
    def save(self) -> None:
        payload = {
            "model_feature_names": self.model_feature_names,
            "anomaly_feature_names": self.anomaly_feature_names,
            "hst": self.hst,
            "calibrator": self.calibrator,
            "online_classifier": self.online_classifier,
            "online_labels": self.online_labels,
            "seen_online": self.seen_online,
            "seed": self.seed,
        }
        with self.online_path.open("wb") as f:
            pickle.dump(payload, f)

        if self.lgbm_model is not None and hasattr(self.lgbm_model, "booster_"):
            self.lgbm_model.booster_.save_model(str(self.lgbm_path))

    def load(self) -> bool:
        loaded_any = False

        if self.online_path.exists():
            with self.online_path.open("rb") as f:
                payload = pickle.load(f)
            self.model_feature_names = payload["model_feature_names"]
            self.anomaly_feature_names = payload["anomaly_feature_names"]
            self.hst = payload["hst"]
            self.calibrator = payload["calibrator"]
            self.online_classifier = payload.get(
                "online_classifier",
                preprocessing.StandardScaler() | linear_model.LogisticRegression(),
            )
            self.online_labels = int(payload.get("online_labels", 0))
            self.seen_online = int(payload.get("seen_online", 0))
            self.seed = int(payload.get("seed", self.seed))
            loaded_any = True

        if self.lgbm_path.exists():
            if lgb is None:
                raise RuntimeError(
                    f"Found {self.lgbm_path}, but lightgbm is not installed."
                )

            booster = lgb.Booster(model_file=str(self.lgbm_path))

            class _BoosterAdapter:
                def __init__(self, booster_obj):
                    self.booster_ = booster_obj

                def predict_proba(self, X):
                    p = np.asarray(self.booster_.predict(X), dtype=np.float64)
                    return np.column_stack([1.0 - p, p])

            self.lgbm_model = _BoosterAdapter(booster)
            loaded_any = True

        return loaded_any


if __name__ == "__main__":
    # Tiny smoke test. It uses the cold-start probability until LightGBM is trained.
    m = FraudModels(state_dir="state")

    sample = {name: 0.0 for name in DEFAULT_MODEL_FEATURES}
    sample.update(
        {
            "log_amount": math.log1p(780000),
            "amount_zscore": 6.5,
            "amount_vs_mean": 12.0,
            "device_new": 1.0,
            "country_new": 1.0,
            "beneficiary_new": 1.0,
            "tx_count_1m": 5.0,
            "screening_rule": 0.0,
            "graph_risk": 0.4,
            "rule_risk": 0.65,
        }
    )

    result = m.predict(sample)
    print(
        {
            "anomaly_score": round(result.anomaly_score, 4),
            "raw_fraud_probability": round(result.raw_fraud_probability, 4),
            "fraud_probability": round(result.fraud_probability, 4),
            "lightgbm_ready": result.lightgbm_ready,
        }
    )
