from pathlib import Path
import asyncio
from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from gateway.services.process_manager import manager
from gateway.services.file_reader import read_tail_csv, count_lines, tally_csv
from gateway.services.reset import reset_dirs

_BLOCK = {"BLOCK", "DECLINE", "REJECT"}
_TRUE = {"True", "true", "1"}
from gateway.config import settings, P3_DIR
from gateway.services.csv_stream import CsvTail

router = APIRouter(prefix="/api/p3", tags=["P3 Real-Time Fraud Shield"])


@router.websocket("/ws/live")
async def websocket_live(websocket: WebSocket):
    await websocket.accept()
    if not manager.is_running("p3"):
        await websocket.close(code=1011, reason="P3 not running")
        return

    tails = {
        "screened": CsvTail(P3_DIR / "output" / "screened_transactions.csv"),
        "decision": CsvTail(P3_DIR / "output" / "decisions.csv"),
    }
    try:
        while manager.is_running("p3"):
            for event_type, tail in tails.items():
                rows = await asyncio.to_thread(tail.read_new_rows)
                for row in rows:
                    await websocket.send_json({"type": event_type, "data": row})
            await asyncio.sleep(0.2)
    except WebSocketDisconnect:
        pass
    except (RuntimeError, OSError):
        try:
            await websocket.close(code=1011, reason="P3 output stream stopped")
        except RuntimeError:
            pass

_REQUIRED_MODELS = [
    P3_DIR / "models" / "lightgbm_fraud.txt",
    P3_DIR / "models" / "calibrator.joblib",
]


@router.post("/start")
async def start_p3():
    missing = [str(m) for m in _REQUIRED_MODELS if not m.exists()]
    if missing:
        raise HTTPException(
            status_code=409,
            detail=f"Models not trained. Run: cd P3 && python -m scripts.train_models. Missing: {missing}",
        )
    python_bin = settings.P3_PYTHON if Path(settings.P3_PYTHON).exists() else "python3"
    cmd = [python_bin, "-m", "src.pipeline"]
    # Run the built-in synthetic generator (~20 rows/sec, unbounded) by leaving
    # TRANSACTION_SOURCE unset, so the dashboard sees continuous live growth
    # instead of a one-shot burst from the finite CSV. Stop kills it cleanly.
    return manager.start_service("p3", cmd, cwd=P3_DIR)


@router.post("/stop")
async def stop_p3(): return manager.stop_service("p3")

@router.post("/reset")
async def reset_p3():
    """Force-stop the pipeline, then clear streamed CSV outputs (trained models kept)."""
    stopped = manager.stop_service("p3")
    result = reset_dirs([P3_DIR / "output"])
    return {"stopped": stopped, **result}

@router.get("/status")
async def status_p3(): return manager.get_status("p3")

@router.get("/logs")
async def get_p3_logs(lines: int = 50): return manager.get_logs("p3", lines)


def get_p3_csv(filename: str, limit: int = 50):
    csv_file = P3_DIR / "output" / filename
    return read_tail_csv(csv_file, limit) if csv_file.exists() else []


@router.get("/count")
async def get_p3_count():
    """True cumulative totals over the whole output file (not the tail window):
    transactions scanned, hard blocks, screening hits, and flagged-in-flow."""
    out = P3_DIR / "output"
    tallied = tally_csv(out / "decisions.csv", {
        "blocked": lambda r: (r.get("decision") or r.get("action_status") or "").upper() in _BLOCK,
        "hits": lambda r: (r.get("screening_hit") in _TRUE
                           or r.get("sender_screening_hit") in _TRUE
                           or r.get("receiver_screening_hit") in _TRUE),
        "flagged": lambda r: r.get("screening_hit") in _TRUE,
    })
    return {
        "decisions": tallied["total"],
        "screened": count_lines(out / "screened_transactions.csv", header=True),
        "blocked": tallied["blocked"],
        "hits": tallied["hits"],
        "flagged": tallied["flagged"],
    }


@router.get("/decisions")
async def get_p3_decisions(limit: int = 50): return get_p3_csv("decisions.csv", limit)
@router.get("/screened")
async def get_p3_screened(limit: int = 50): return get_p3_csv("screened_transactions.csv", limit)
@router.get("/account-window")
async def get_p3_account_window(limit: int = 50): return get_p3_csv("account_window_state.csv", limit)
@router.get("/fanin")
async def get_p3_fanin(limit: int = 50): return get_p3_csv("fanin_state.csv", limit)
@router.get("/fanout")
async def get_p3_fanout(limit: int = 50): return get_p3_csv("fanout_state.csv", limit)
@router.get("/point-fanin")
async def get_p3_point_fanin(limit: int = 50): return get_p3_csv("point_fanin.csv", limit)
@router.get("/point-fanout")
async def get_p3_point_fanout(limit: int = 50): return get_p3_csv("point_fanout.csv", limit)
@router.get("/point-features")
async def get_p3_point_features(limit: int = 50): return get_p3_csv("point_features.csv", limit)
@router.get("/velocity-features")
async def get_p3_velocity_features(limit: int = 50): return get_p3_csv("velocity_features.csv", limit)
