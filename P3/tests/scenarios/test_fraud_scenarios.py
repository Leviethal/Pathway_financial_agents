from src.decision.decision_engine import make_decision


def test_clear_and_suspicious_scenario_decisions():
    assert make_decision(False, 0.05, "") == ("ALLOW", "LOW_RISK")
    assert make_decision(False, 0.45, "HIGH_VELOCITY") == ("FLAG", "HIGH_VELOCITY")
    assert make_decision(False, 0.72, "HIGH_VELOCITY") == ("HOLD", "HIGH_VELOCITY")
    assert make_decision(False, 0.95, "SCREENING_HIT") == ("DECLINE", "SCREENING_HIT")
    assert make_decision(False, 0.995, "CRITICAL_RISK") == ("LOCK", "CRITICAL_RISK")
    assert make_decision(True, 0.0, "") == ("DECLINE", "SANCTIONS_OR_BLACKLIST_HIT")
