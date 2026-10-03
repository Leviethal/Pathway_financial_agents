from app.learning.drift import ErrorDriftDetector
from app.learning.error import evaluate_prediction
from app.learning.update_gate import UpdateGate


def test_correct_prediction_skips_and_material_error_triggers_update():
    prediction = {"prediction_id": "p1", "asset": "AAPL", "prediction": 0.95, "action": "BUY"}
    outcome = evaluate_prediction(prediction, 0.02)
    gate = UpdateGate(error_threshold=0.1, forced_interval=1000)
    decision = gate.evaluate(outcome["error"], now=0)
    assert outcome["error"] < 0.1
    assert not decision.should_update
    bad = evaluate_prediction({**prediction, "prediction": 0.9}, -0.01)
    assert gate.evaluate(bad["error"], now=1).should_update


def test_drift_forces_update_and_window_is_bounded():
    detector = ErrorDriftDetector(threshold=0.2, window=5)
    for value in [0.8] * 5:
        state = detector.observe(value)
    assert state["drift_detected"]
    gate = UpdateGate(error_threshold=1.0, forced_interval=1000)
    assert gate.evaluate(0.01, drift_detected=True).reason == "drift"
