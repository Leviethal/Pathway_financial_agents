FEATURE_NAMES = [
    "return_5s", "return_1m", "return_5m", "volatility_1m", "volatility_5m",
    "momentum_1m", "momentum_5m", "volume_30s", "volume_5m",
    "news_sentiment_5m", "news_count_5m", "anomaly_score",
]


def feature_vector(features: dict) -> list[float]:
    return [float(features.get(name, 0.0) or 0.0) for name in FEATURE_NAMES]
