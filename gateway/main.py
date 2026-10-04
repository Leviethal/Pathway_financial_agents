import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from gateway.config import settings
from gateway.routers import p1_router, p2_router, p3_router
from gateway.services.process_manager import manager

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

# Patterns that identify child processes we own — killed on startup so a
# gateway restart never leaves orphaned P1/P2/P3 processes behind.
_ORPHAN_PATTERNS = [
    "src.pipeline",           # P3
    "P2/venv/bin/python",     # P2 engine / agent
    "P1/venv/bin/uvicorn",    # P1
    "case_agent.py",
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    killed = manager.kill_orphans(_ORPHAN_PATTERNS)
    if killed:
        logging.getLogger("gateway").info("killed %d orphan(s) on startup: %s", len(killed), killed)
    yield


app = FastAPI(
    title=settings.APP_NAME,
    description="The complete Gateway API connecting your frontend to P1, P2, and P3.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

app.include_router(p1_router.router)
app.include_router(p2_router.router)
app.include_router(p3_router.router)


@app.get("/")
def root():
    return {
        "status": "online",
        "interactive_docs": "/docs",
        "endpoints": {
            "p1": "/api/p1",
            "p2": "/api/p2",
            "p3": "/api/p3",
        },
    }
