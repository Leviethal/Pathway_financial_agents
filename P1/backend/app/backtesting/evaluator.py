from app.backtesting.metrics import classification_metrics, trading_metrics


def evaluate_backtest(labels, probabilities, strategy_returns, latencies_ms) -> dict:
    import numpy as np
    values = np.asarray(latencies_ms, dtype=float)
    latency = ({"p50_ms": float(np.percentile(values, 50)),
                "p95_ms": float(np.percentile(values, 95)),
                "p99_ms": float(np.percentile(values, 99))} if len(values)
               else {"p50_ms": 0.0, "p95_ms": 0.0, "p99_ms": 0.0})
    return {"classification": classification_metrics(labels, probabilities),
            "trading": trading_metrics(strategy_returns), "latency": latency}
