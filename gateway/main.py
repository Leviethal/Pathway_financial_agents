from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from gateway.config import settings
from gateway.routers import p1_router, p2_router, p3_router

app = FastAPI(
    title=settings.APP_NAME,
    description="The complete Gateway API connecting your frontend to P1, P2, and P3.",
    version="1.0.0"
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
        }
    }
