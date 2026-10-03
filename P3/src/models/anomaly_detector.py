"""Online anomaly detection using River."""


def detect_anomaly(features):
    from river.anomaly import HalfSpaceTrees

    if not hasattr(detect_anomaly, "model"):
        detect_anomaly.model = HalfSpaceTrees(n_trees=10, height=8, window_size=250, seed=42)
    sample = {str(key): float(value or 0) for key, value in (features or {}).items()
              if isinstance(value, (int, float))}
    score = float(detect_anomaly.model.score_one(sample))
    detect_anomaly.model.learn_one(sample)
    return score
