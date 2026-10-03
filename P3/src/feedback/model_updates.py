"""Versioned production model updates."""


def validate_challenger(metrics, *, min_auc=0.70, max_brier=0.25):
    """Record an explicit holdout validation result for the current challenger."""
    import json
    from pathlib import Path

    challenger_path = Path("models/registry/challenger.json")
    challenger = json.loads(challenger_path.read_text(encoding="utf-8"))
    auc = float((metrics or {}).get("roc_auc", 0.0))
    brier = float((metrics or {}).get("brier_score", 1.0))
    challenger["validation"] = {"roc_auc": auc, "brier_score": brier}
    challenger["validated"] = auc >= min_auc and brier <= max_brier
    challenger_path.write_text(json.dumps(challenger, indent=2), encoding="utf-8")
    return challenger


def promote_model():
    """Promote a registered challenger after an explicit validation result."""
    import json
    from pathlib import Path

    registry = Path("models/registry")
    challenger_path = registry / "challenger.json"
    if not challenger_path.exists():
        raise FileNotFoundError("No challenger has been registered")
    challenger = json.loads(challenger_path.read_text(encoding="utf-8"))
    if challenger.get("validated") is not True:
        raise ValueError("Only a validated challenger can be promoted")
    version = str(challenger["version"])
    if not (registry / version).is_dir():
        raise FileNotFoundError(f"Challenger model not found: {version}")
    (registry / "active.json").write_text(
        json.dumps({"version": version}, indent=2), encoding="utf-8"
    )
    return version
