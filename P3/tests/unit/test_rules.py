from src.decision.decision_engine import make_decision
from src.decision.rules import _evaluate_rules


def test_screening_hit_has_precedence_over_other_rules():
    risk, reason = _evaluate_rules(100, 1, 1, 1, 1, False, True)

    assert risk == 1.0
    assert reason == "SCREENING_HIT"


def test_rule_reasons_are_deterministic():
    risk, reason = _evaluate_rules(75000, 12, 9, 10, 2, True, False)

    assert risk == 0.9
    assert reason == "HIGH_AMOUNT|HIGH_VELOCITY|HIGH_FANOUT|GRAPH_FANOUT|CROSS_BORDER"


def test_decision_thresholds_are_machine_only():
    assert make_decision(False, 0.0, "") == ("ALLOW", "LOW_RISK")
    assert make_decision(False, 0.70, "HIGH_VELOCITY") == ("HOLD", "HIGH_VELOCITY")
    assert make_decision(True, 0.0, "") == ("DECLINE", "SANCTIONS_OR_BLACKLIST_HIT")
