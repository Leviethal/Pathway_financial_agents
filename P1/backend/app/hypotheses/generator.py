def generate_hypothesis(asset: str, prediction: float, confidence: float,
                        features: dict, risk: dict) -> dict:
    if not risk.get("approved"):
        direction = "HOLD"
    else:
        direction = risk.get("action", "HOLD")
    reasons = []
    if abs(float(features.get("momentum_1m", 0))) > 0.005:
        reasons.append("strong short-term momentum")
    if abs(float(features.get("news_sentiment_5m", 0))) > 0.3:
        reasons.append("material recent news sentiment")
    if float(features.get("volume_30s", 0)) > 1.5 * max(float(features.get("volume_5m", 0)) / 10, 1):
        reasons.append("abnormal recent volume")
    if float(features.get("anomaly_score", 0)) > 0.6:
        reasons.append("unusual price movement")
    return {"asset": asset, "direction": direction, "confidence": float(confidence),
            "prediction": float(prediction), "reasons": reasons or ["model probability and risk policy"],
            "approved": bool(risk.get("approved")), "risk_reasons": risk.get("reasons", [])}
