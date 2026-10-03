def evaluate_prediction(prediction: dict, actual_value: float) -> dict:
    predicted = float(prediction["prediction"])
    actual = float(actual_value)
    action = prediction.get("action", "HOLD")
    direction = 1 if action == "BUY" else (-1 if action == "SELL" else 0)
    actual_label = 1.0 if actual > 0 else 0.0
    calibration_error = abs(predicted - actual_label)
    return {
        "prediction_id": prediction["prediction_id"],
        "asset": prediction["asset"], "prediction": predicted,
        "actual_value": actual, "error": calibration_error,
        "relative_error": calibration_error / abs(actual_label) if actual_label else None,
        "direction_correct": (predicted >= 0.5) == (actual > 0),
        "actual_label": int(actual > 0),
        "pnl": direction * actual,
        "calibration_error": calibration_error,
    }
