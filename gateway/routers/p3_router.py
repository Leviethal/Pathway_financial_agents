from pathlib import Path
from fastapi import APIRouter, HTTPException
from gateway.services.process_manager import manager
from gateway.services.file_reader import read_tail_csv
from gateway.config import settings, P3_DIR

router = APIRouter(prefix="/api/p3", tags=["P3 Real-Time Fraud Shield"])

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
    # Use the finite CSV stream by default so the pipeline exits cleanly
    # rather than running the unbounded synthetic generator forever.
    env = {"TRANSACTION_SOURCE": str(P3_DIR / "data" / "streams" / "transactions")}
    return manager.start_service("p3", cmd, cwd=P3_DIR, env=env)


@router.post("/stop")
async def stop_p3(): return manager.stop_service("p3")

@router.get("/status")
async def status_p3(): return manager.get_status("p3")

@router.get("/logs")
async def get_p3_logs(lines: int = 50): return manager.get_logs("p3", lines)


def get_p3_csv(filename: str, limit: int = 50):
    csv_file = P3_DIR / "output" / filename
    return read_tail_csv(csv_file, limit) if csv_file.exists() else []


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
