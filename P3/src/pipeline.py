import pathway as pw
from pathlib import Path
import os

from src.ingestion.transactions import create_transaction_stream,create_csv_transaction_stream
from src.schemas import ProfileSchema,MerchantSchema,ScreeningSchema
from src.enrichment.enrichment import enrich_transactions
from src.screening.hot_path import apply_screening
from src.features.windows import (
    prepare_feature_input,
    create_account_window_state,
    create_point_in_time_features
)

from src.features.graph import (
    prepare_graph_input,
    create_graph_state,
    create_point_in_time_graph_features
)
from src.features.velocity import calculate_velocity
from src.models.fraud_model import predict_raw,predict_calibrated
from src.models.anomaly import anomaly_score
from src.decision.rules import rule_risk,rule_reason
from src.decision.risk_fusion import fuse_risk
from src.decision.decision_engine import decision_action,decision_reason
from src.decision.action_gateway import action_status,analyst_review_required

def load_reference_data():
    profiles_path=Path(os.getenv("PROFILE_SOURCE", "data/reference/profiles.csv"))
    merchants_path=Path(os.getenv("MERCHANT_SOURCE", "data/reference/merchants.csv"))
    profiles_mode="streaming" if profiles_path.is_dir() else "static"
    merchants_mode="streaming" if merchants_path.is_dir() else "static"
    profiles=pw.io.csv.read(str(profiles_path),schema=ProfileSchema,mode=profiles_mode)
    merchants=pw.io.csv.read(str(merchants_path),schema=MerchantSchema,mode=merchants_mode)
    screening_path=Path(os.getenv("SCREENING_SOURCE", "data/reference/screening.csv"))
    screening_mode="streaming" if screening_path.is_dir() else "static"
    screening=pw.io.csv.read(str(screening_path),schema=ScreeningSchema,mode=screening_mode)
    return profiles,merchants,screening


def create_decision_input(
    screened,
    point_features,
    point_fanout,
    point_fanin,
    velocity_features
):
    result=(
        screened
        .join(
            point_features,
            screened.sender_account_id==point_features.account_id,
            screened.event_time==point_features.event_time,
            how=pw.JoinMode.LEFT
        )
        .select(
            *pw.left,
            transaction_count=pw.right.transaction_count,
            total_amount=pw.right.total_amount,
            max_amount=pw.right.max_amount,
            unique_receivers=pw.right.unique_receivers,
            unique_devices=pw.right.unique_devices,
            unique_ips=pw.right.unique_ips,
        )
    )

    result=(
        result
        .join(
            velocity_features,
            result.sender_account_id==velocity_features.account_id,
            result.event_time==velocity_features.event_time,
            how=pw.JoinMode.LEFT
        )
        .select(
            *pw.left,
            inflow=pw.right.inflow,
            outflow=pw.right.outflow,
            velocity=pw.right.velocity,
        )
    )

    result=(
        result
        .join(
            point_fanout,
            result.sender_account_id==point_fanout.account_id,
            result.event_time==point_fanout.event_time,
            how=pw.JoinMode.LEFT
        )
        .select(
            *pw.left,
            fanout=pw.right.fanout,
        )
    )

    result=(
        result
        .join(
            point_fanin,
            result.receiver_account_id==point_fanin.account_id,
            result.event_time==point_fanin.event_time,
            how=pw.JoinMode.LEFT
        )
        .select(
            *pw.left,
            fanin=pw.right.fanin,
        )
    )

    result=result.with_columns(
        cross_border=(
            pw.this.sender_country!=pw.this.receiver_country
        )
    )

    result=result.with_columns(
        raw_fraud_probability=predict_raw(
            pw.this.amount,
            pw.this.transaction_count,
            pw.this.total_amount,
            pw.this.max_amount,
            pw.this.unique_receivers,
            pw.this.unique_devices,
            pw.this.unique_ips,
            pw.this.fanout,
            pw.this.fanin,
            pw.this.cross_border,
            pw.this.screening_hit,
        ),
        fraud_probability=predict_calibrated(
            pw.this.amount,
            pw.this.transaction_count,
            pw.this.total_amount,
            pw.this.max_amount,
            pw.this.unique_receivers,
            pw.this.unique_devices,
            pw.this.unique_ips,
            pw.this.fanout,
            pw.this.fanin,
            pw.this.cross_border,
            pw.this.screening_hit,
        ),
        anomaly_risk=anomaly_score(
            pw.this.amount,
            pw.this.transaction_count,
            pw.this.total_amount,
            pw.this.max_amount,
            pw.this.unique_receivers,
            pw.this.unique_devices,
            pw.this.fanout,
            pw.this.fanin,
        ),
        rule_risk=rule_risk(
            pw.this.amount,
            pw.this.transaction_count,
            pw.this.unique_receivers,
            pw.this.fanout,
            pw.this.fanin,
            pw.this.cross_border,
            pw.this.screening_hit,
        ),
        rule_reason=rule_reason(
            pw.this.amount,
            pw.this.transaction_count,
            pw.this.unique_receivers,
            pw.this.fanout,
            pw.this.fanin,
            pw.this.cross_border,
            pw.this.screening_hit,
        ),
    )

    result=result.with_columns(
        graph_risk=pw.coalesce(
            pw.this.fanout,
            0
        )/10.0,
    )

    result=result.with_columns(
        risk_score=fuse_risk(
            pw.this.fraud_probability,
            pw.this.anomaly_risk,
            pw.this.rule_risk,
            pw.this.graph_risk,
        )
    )

    result=result.with_columns(
        decision=decision_action(
            pw.this.screening_hit,
            pw.this.risk_score,
            pw.this.rule_reason,
        ),
        decision_reason=decision_reason(
            pw.this.screening_hit,
            pw.this.risk_score,
            pw.this.rule_reason,
        ),
    )
    return result.with_columns(
        action_status=action_status(pw.this.decision),
        analyst_review_required=analyst_review_required(pw.this.decision),
        evidence=pw.this.rule_reason,
        model_version="lightgbm_fraud.txt",
        rule_version="rules-v1",
        screening_version=pw.coalesce(
            pw.this.sender_list_type,
            pw.coalesce(pw.this.receiver_list_type, "none")
        ),
    )

def main():
    Path("output").mkdir(parents=True,exist_ok=True)

    transaction_source=os.getenv("TRANSACTION_SOURCE")
    transactions=(
        create_csv_transaction_stream(transaction_source, mode="streaming")
        if transaction_source
        else create_transaction_stream(input_rate=20, nb_rows=None)
    )

    profiles,merchants,screening=load_reference_data()

    enriched=enrich_transactions(
        transactions,
        profiles,
        merchants
    )

    screened=apply_screening(
        enriched,
        screening
    )

    feature_input=prepare_feature_input(
        screened
    )

    graph_input=prepare_graph_input(
        screened
    )

    window_state=create_account_window_state(
        feature_input
    )

    fanout_state,fanin_state=create_graph_state(
        graph_input
    )

    point_features=create_point_in_time_features(
        feature_input
    )

    point_fanout,point_fanin=create_point_in_time_graph_features(
        graph_input
    )

    velocity_features=calculate_velocity(feature_input)

    decision_input=create_decision_input(
        screened,
        point_features,
        point_fanout,
        point_fanin,
        velocity_features
    )

    pw.io.csv.write(
        screened,
        "output/screened_transactions.csv"
    )

    pw.io.csv.write(
        window_state,
        "output/account_window_state.csv"
    )

    pw.io.csv.write(
        fanout_state,
        "output/fanout_state.csv"
    )

    pw.io.csv.write(
        fanin_state,
        "output/fanin_state.csv"
    )

    pw.io.csv.write(
        point_features,
        "output/point_features.csv"
    )

    pw.io.csv.write(
        point_fanout,
        "output/point_fanout.csv"
    )

    pw.io.csv.write(
        point_fanin,
        "output/point_fanin.csv"
    )

    pw.io.csv.write(
        velocity_features,
        "output/velocity_features.csv"
    )

    pw.io.csv.write(
        decision_input,
        "output/decisions.csv"
    )

    pw.run(
        monitoring_level=pw.MonitoringLevel.ALL,
        with_http_server=True
    )

if __name__=="__main__":
    main()
