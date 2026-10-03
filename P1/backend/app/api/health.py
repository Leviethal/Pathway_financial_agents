from fastapi import APIRouter, Request

router = APIRouter()


@router.get("/health")
async def health(request: Request):
    service = getattr(request.app.state, "service", None)
    return {"status": "ok" if service else "starting",
            "model_version": service.runtime.version if service else None}
