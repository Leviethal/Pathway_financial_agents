import numpy as np
from xgboost import XGBClassifier

from app.streaming.aggregations import FEATURE_NAMES


def make_training_data(rows: int = 4000, seed: int = 42):
    rng = np.random.default_rng(seed)
    X = rng.normal(0, 1, size=(rows, len(FEATURE_NAMES)))
    X[:, 0:3] *= 0.01
    X[:, 3:5] = np.abs(X[:, 3:5]) * 0.01
    X[:, 7:9] = np.abs(X[:, 7:9])
    X[:, 9] = np.clip(X[:, 9], -1, 1)
    logits = (90 * X[:, 0] + 55 * X[:, 5] + 0.75 * X[:, 9]
              + 0.10 * X[:, 11] - 0.35 * X[:, 3] + rng.normal(0, 0.7, rows))
    y = (logits > np.quantile(logits, 0.56)).astype(np.int32)
    return X.astype(np.float32), y


def make_model(seed: int = 42) -> XGBClassifier:
    return XGBClassifier(n_estimators=80, max_depth=3, learning_rate=0.06,
                         subsample=0.9, colsample_bytree=0.9, reg_lambda=2,
                         objective="binary:logistic", eval_metric="logloss",
                         n_jobs=1, random_state=seed, tree_method="hist")


def train_initial(rows: int = 4000, seed: int = 42):
    X, y = make_training_data(rows, seed)
    split = int(rows * 0.8)
    model = make_model(seed)
    model.fit(X[:split], y[:split], eval_set=[(X[split:], y[split:])], verbose=False)
    metrics = {"validation_accuracy": float((model.predict(X[split:]) == y[split:]).mean()),
               "validation_rows": int(rows - split)}
    return model, metrics


def train_candidate(X, y, seed: int = 43):
    model = make_model(seed)
    model.fit(np.asarray(X, dtype=np.float32), np.asarray(y, dtype=np.int32), verbose=False)
    return model
