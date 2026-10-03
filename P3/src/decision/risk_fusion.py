from pathlib import Path

import pathway as pw
import yaml


with (Path(__file__).parents[2]/"config"/"thresholds.yaml").open() as stream:
    FUSION_WEIGHTS=yaml.safe_load(stream)["fusion"]


@pw.udf
def fuse_risk(
    fraud_probability,
    anomaly_score,
    rule_risk,
    graph_risk
):

    fraud_probability=float(fraud_probability or 0)
    anomaly_score=float(anomaly_score or 0)
    rule_risk=float(rule_risk or 0)
    graph_risk=float(graph_risk or 0)

    score=(
        FUSION_WEIGHTS["model"]*fraud_probability
        +FUSION_WEIGHTS["anomaly"]*anomaly_score
        +FUSION_WEIGHTS["rules"]*rule_risk
        +FUSION_WEIGHTS["graph"]*graph_risk
    )

    return min(max(score,0.0),1.0)