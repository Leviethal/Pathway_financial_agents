"""Incremental model updates after validated outcomes."""


def update_online_model(features, label):
    """Incrementally update a River logistic model from validated outcomes."""
    from river import linear_model, preprocessing

    if not hasattr(update_online_model, "model"):
        update_online_model.model = preprocessing.StandardScaler() | linear_model.LogisticRegression()
    sample = {str(key): float(value or 0) for key, value in (features or {}).items()
              if isinstance(value, (int, float))}
    model = update_online_model.model
    prediction = model.predict_proba_one(sample).get(True, 0.0)
    model.learn_one(sample, bool(label))
    return float(prediction)
