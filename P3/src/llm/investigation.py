"""Asynchronous fraud investigation assistance."""


def investigate_case(case_facts):
    """Create a review brief grounded only in supplied pipeline evidence.

    A provider can be added by the asynchronous caller; this safe baseline
    never invents facts or participates in transaction authorization.
    """
    facts = dict(case_facts or {})
    evidence = facts.get("evidence", [])
    return {
        "transaction_id": facts.get("transaction_id"),
        "summary": "Review the transaction using the recorded evidence below.",
        "evidence": list(evidence) if isinstance(evidence, (list, tuple)) else [evidence],
        "decision": facts.get("decision"),
        "requires_human_review": True,
    }
