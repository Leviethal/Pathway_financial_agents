import json
import logging

import httpx

from app.config.settings import get_settings
from app.knowledge.event_extractor import extract_event

logger = logging.getLogger("financial_intelligence.knowledge")


async def interpret_text(text: str, assets: list[str] | None = None, source: str = "news") -> dict:
    """Asynchronous optional LLM extraction with a deterministic offline fallback."""
    settings = get_settings()
    fallback = extract_event(text, assets, source)
    if not settings.llm_api_key or not settings.llm_base_url:
        return fallback
    url = settings.llm_base_url.rstrip("/") + "/chat/completions"
    payload = {"model": "gpt-4o-mini", "temperature": 0,
               "messages": [{"role": "system", "content": "Extract JSON only: assets, event_type, sentiment (-1..1), importance (0..1), entities, summary. Never infer facts absent from text."},
                            {"role": "user", "content": text[:12000]}],
               "response_format": {"type": "json_object"}}
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            response = await client.post(url, headers={"Authorization": f"Bearer {settings.llm_api_key}"}, json=payload)
            response.raise_for_status()
            result = json.loads(response.json()["choices"][0]["message"]["content"])
            result["source"] = source
            result["sentiment"] = max(-1.0, min(1.0, float(result.get("sentiment", fallback["sentiment"]))))
            result["importance"] = max(0.0, min(1.0, float(result.get("importance", fallback["importance"]))))
            return result
    except Exception:
        logger.exception("knowledge extraction failed; using local extraction")
        return fallback
