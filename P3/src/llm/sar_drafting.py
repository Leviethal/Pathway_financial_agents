"""LLM-assisted SAR drafting."""


def draft_sar(case_facts):
    """Draft a fact-only SAR outline; submission always requires human review."""
    facts = dict(case_facts or {})
    validated = facts.get("validated_facts", {})
    if not isinstance(validated, dict):
        raise TypeError("validated_facts must be a mapping")
    lines = [f"{key}: {value}" for key, value in validated.items()]
    return {
        "transaction_id": facts.get("transaction_id"),
        "draft": "Suspicious activity review\n" + "\n".join(lines),
        "sources": list(validated),
        "requires_human_review": True,
        "submitted": False,
    }
