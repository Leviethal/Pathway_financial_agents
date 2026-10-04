from pathlib import Path
from fastapi import APIRouter
from gateway.services.process_manager import manager
from gateway.services.file_reader import read_tail_csv
from gateway.config import settings, P3_DIR

router = APIRouter(prefix="/api/p3", tags=["P3 Real-Time Fraud Shield"])

@router.post("/start")
async def start_p3():
    python_bin = settings.P3_PYTHON if Path(settings.P3_PYTHON).exists() else "python3"
    cmd = [python_bin, "-m", "src.pipeline"]
    return manager.start_service("p3", cmd, cwd=P3_DIR)

@router.post("/stop")
async def stop_p3(): return manager.stop_service("p3")

@router.get("/status")
async def status_p3(): return manager.get_status("p3")

def get_p3_csv(filename: str, limit: int = 50):
    csv_file = P3_DIR / "output" / filename
    return read_tail_csv(csv_file, limit) if csv_file.exists() else []

@router.get("/decisions")
async def get_p3_decisions(limit: int = 50): return get_p3_csv("decisions.csv", limit)
@router.get("/account-window")
async def get_p3_account_window(limit: int = 50): return get_p3_csv("account_window_state.csv", limit)
@router.get("/screened")
async def get_p3_screened(limit: int = 50): return get_p3_csv("screened_transactions.csv", limit)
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
