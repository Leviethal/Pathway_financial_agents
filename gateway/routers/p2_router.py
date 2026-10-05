import json
from pathlib import Path
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from gateway.services.process_manager import manager
from gateway.services.file_reader import read_tail_jsonl, count_lines, tally_jsonl
from gateway.services.reset import reset_dirs
from gateway.config import settings, P2_DIR

router = APIRouter(prefix="/api/p2", tags=["P2 Streaming Fraud Engine"])


class P2StartRequest(BaseModel):
    mode: str = "stream"  # stream keeps running; pathway/batch are one-shot


@router.post("/start")
async def start_p2(req: P2StartRequest):
    if req.mode not in ["stream", "batch", "pathway"]:
        raise HTTPException(status_code=400, detail="mode must be stream | batch | pathway")
    python_bin = settings.P2_PYTHON if Path(settings.P2_PYTHON).exists() else "python3"
    cmd = [python_bin, "app.py", "--mode", req.mode]
    return manager.start_service("p2_engine", cmd, cwd=P2_DIR)


@router.post("/start-agent")
async def start_p2_agent():
    python_bin = settings.P2_PYTHON if Path(settings.P2_PYTHON).exists() else "python3"
    cmd = [python_bin, "case_agent.py"]
    return manager.start_service("p2_agent", cmd, cwd=P2_DIR)


@router.post("/stop")
async def stop_p2():
    return {"engine": manager.stop_service("p2_engine"), "agent": manager.stop_service("p2_agent")}


@router.post("/reset")
async def reset_p2():
    """Force-stop engine + agent, then clear all streamed state (decisions, cases, models…)."""
    stopped = {"engine": manager.stop_service("p2_engine"), "agent": manager.stop_service("p2_agent")}
    result = reset_dirs([P2_DIR / "state"])
    return {"stopped": stopped, **result}


@router.get("/status")
async def status_p2():
    return {"engine": manager.get_status("p2_engine"), "agent": manager.get_status("p2_agent")}


@router.get("/logs")
async def get_p2_logs(lines: int = 50): return manager.get_logs("p2_engine", lines)


def get_p2_jsonl(filename: str, limit: int = 50):
    filepath = P2_DIR / "state" / filename
    return read_tail_jsonl(filepath, limit) if filepath.exists() else []


@router.get("/count")
async def get_p2_count():
    """True cumulative totals over the whole decisions file (not the tail window):
    decisions scored, flagged, declined, allowed."""
    state = P2_DIR / "state"
    t = tally_jsonl(state / "decisions.jsonl", {
        "flagged": lambda d: d.get("action") == "FLAG",
        "declined": lambda d: d.get("action") == "DECLINE",
        "allowed": lambda d: d.get("action") == "ALLOW",
    })
    return {
        "decisions": t["total"],
        "flagged": t["flagged"],
        "declined": t["declined"],
        "allowed": t["allowed"],
        "cases": count_lines(state / "case_queue.jsonl"),
    }


@router.get("/metrics")
async def get_p2_metrics():
    metrics_file = P2_DIR / "state" / "metrics.json"
    if not metrics_file.exists():
        return {"message": "No metrics generated yet."}
    with open(metrics_file, "r") as f:
        return json.load(f)


@router.get("/decisions")
async def get_p2_decisions(limit: int = 50): return get_p2_jsonl("decisions.jsonl", limit)
@router.get("/pathway-decisions")
async def get_p2_pathway_decisions(limit: int = 50): return get_p2_jsonl("pathway_decisions.jsonl", limit)
@router.get("/predictions")
async def get_p2_predictions(limit: int = 50): return get_p2_jsonl("predictions.jsonl", limit)
@router.get("/labels")
async def get_p2_labels(limit: int = 50): return get_p2_jsonl("labeled_examples.jsonl", limit)
@router.get("/case-queue")
async def get_p2_case_queue(limit: int = 20): return get_p2_jsonl("case_queue.jsonl", limit)
@router.get("/cases")
async def get_p2_processed_cases(limit: int = 20): return get_p2_jsonl("cases.jsonl", limit)
@router.get("/analyst-notifications")
async def get_p2_analyst_notifications(limit: int = 20): return get_p2_jsonl("analyst_notifications.jsonl", limit)
@router.get("/sar-drafts")
async def get_p2_sar_drafts(limit: int = 20): return get_p2_jsonl("sar_drafts.jsonl", limit)
