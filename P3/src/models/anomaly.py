from river import anomaly
import pathway as pw


HST=anomaly.HalfSpaceTrees(
    n_trees=10,
    height=8,
    window_size=250,
    seed=42
)


@pw.udf(return_type=float)
def anomaly_score(
    transaction_amount,
    transaction_count,
    total_amount,
    max_amount,
    unique_receivers,
    unique_devices,
    fanout,
    fanin
):

    x={
        "transaction_amount":float(transaction_amount or 0),
        "transaction_count":float(transaction_count or 0),
        "total_amount":float(total_amount or 0),
        "max_amount":float(max_amount or 0),
        "unique_receivers":float(unique_receivers or 0),
        "unique_devices":float(unique_devices or 0),
        "fanout":float(fanout or 0),
        "fanin":float(fanin or 0),
    }

    score=HST.score_one(x)

    HST.learn_one(x)

    return float(score)