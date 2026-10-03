import numpy as np
from sklearn.metrics import accuracy_score, confusion_matrix, precision_score, recall_score, f1_score, roc_auc_score


def classification_metrics(labels, probabilities, threshold: float = 0.5) -> dict:
    y = np.asarray(labels, dtype=int)
    score = np.asarray(probabilities, dtype=float)
    if not len(y):
        return {"samples": 0, "accuracy": 0, "precision": 0, "recall": 0, "f1": 0, "roc_auc": None,
                "confusion_matrix": [[0, 0], [0, 0]]}
    predicted = score >= threshold
    auc = float(roc_auc_score(y, score)) if len(set(y)) > 1 else None
    return {"samples": len(y), "threshold": threshold,
            "accuracy": float(accuracy_score(y, predicted)),
            "precision": float(precision_score(y, predicted, zero_division=0)),
            "recall": float(recall_score(y, predicted, zero_division=0)),
            "f1": float(f1_score(y, predicted, zero_division=0)),
            "roc_auc": auc, "confusion_matrix": confusion_matrix(y, predicted, labels=[0, 1]).tolist()}


def trading_metrics(returns) -> dict:
    values = np.asarray(returns, dtype=float)
    if not len(values):
        return {"total_return": 0.0, "volatility": 0.0, "max_drawdown": 0.0,
                "sharpe": 0.0, "win_rate": 0.0}
    equity = np.cumprod(1 + values)
    peak = np.maximum.accumulate(np.r_[1.0, equity])[1:]
    drawdowns = 1 - equity / peak
    volatility = float(np.std(values, ddof=1)) if len(values) > 1 else 0.0
    sharpe = float(np.mean(values) / volatility * np.sqrt(len(values))) if volatility > 1e-12 else 0.0
    return {"total_return": float(equity[-1] - 1), "volatility": volatility,
            "max_drawdown": float(np.max(drawdowns)), "sharpe": sharpe,
            "win_rate": float(np.mean(values > 0))}
