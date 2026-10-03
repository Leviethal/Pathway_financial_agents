"""Fraud probability calibration."""


def calibrate_probability(raw_probability):
    """Calibrate a raw probability using the persisted isotonic model if present."""
    from pathlib import Path
    import joblib

    value = min(1.0, max(0.0, float(raw_probability or 0.0)))
    path = Path("models/calibrator.joblib")
    if not path.exists():
        return value
    calibrator = joblib.load(path)
    return min(1.0, max(0.0, float(calibrator.predict([value])[0])))
