import re

POSITIVE = {"beat", "beats", "growth", "upgrade", "profit", "surge", "record", "strong", "approval"}
NEGATIVE = {"miss", "misses", "downgrade", "loss", "lawsuit", "probe", "cut", "weak", "delay"}


def extract_event(text: str, assets: list[str] | None = None, source: str = "text") -> dict:
    text = text[:100_000]
    upper = text.upper()
    known = [asset.upper() for asset in (assets or [])]
    found = [asset for asset in known if re.search(rf"(?<![A-Z0-9]){re.escape(asset)}(?![A-Z0-9])", upper)]
    words = set(re.findall(r"[a-z]+", text.lower()))
    pos, neg = len(words & POSITIVE), len(words & NEGATIVE)
    sentiment = (pos - neg) / max(1, pos + neg)
    importance = min(1.0, 0.25 + 0.15 * (pos + neg) + min(len(text) / 5000, 0.2))
    return {"assets": found, "event_type": "earnings" if "EARNINGS" in upper else "news",
            "sentiment": sentiment, "importance": importance,
            "entities": found, "source": source, "summary": text[:280]}
