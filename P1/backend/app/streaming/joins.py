def attach_news_features(market_features, news_features):
    """Join compact per-asset feature tables when their event-time keys align."""
    import pathway as pw
    return (market_features.join(
        news_features,
        market_features.asset == news_features.asset,
        market_features.window_end == news_features.window_end,
        how=pw.JoinMode.LEFT,
    ).select(
        *pw.left,
        news_sentiment_5m=pw.coalesce(pw.right.news_sentiment_5m, 0.0),
        news_count_5m=pw.coalesce(pw.right.news_count_5m, 0),
    ))
